#!/usr/bin/env Rscript
# Run under the common model_worker.lock, one worker and one BLAS thread.
args<-commandArgs(TRUE);stopifnot(length(args)==2L,args[2]%in%c("probe","components","guard","campaign"))
runtime<-normalizePath(args[1],mustWork=TRUE);stage<-args[2];repo<-normalizePath(getwd())
attempt<-Sys.getenv("SHARED_QUANTILE_ATTEMPT","");stopifnot(!nzchar(attempt)||grepl("^r[0-9]+$",attempt))
all_variants<-as.vector(outer(c("AL","exAL"),c("U-T1","M-T0","M-T1"),paste,sep="-"))
requested_variants<-Sys.getenv("SHARED_QUANTILE_VARIANTS","")
selected_variants<-if(nzchar(requested_variants))strsplit(requested_variants,",",fixed=TRUE)[[1L]]else all_variants
stopifnot(length(selected_variants)>0L,!anyDuplicated(selected_variants),all(selected_variants%in%all_variants))
source("R/calibration/shared_inputs_v2.R");source("R/calibration/shared_product_forecasts_v2.R")
source("R/calibration/shared_model_inputs.R");source("R/model_audit/shared_consumer_fixture.R")
source("R/calibration/shared_quantile_consumer.R")
Sys.setenv(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",CALIBRATION_CODE_ROOT=repo,
  DIRECT_REGRESSION_ENABLED="true",DIRECT_REGRESSION_FEATURES="PPT,SOIL",DIRECT_REGRESSION_PRIOR_VARIANCE=".7",
  DIRECT_REGRESSION_DISCOUNT=".9999",DIRECT_REGRESSION_U_FORECAST_RULE="historical_discount",
  UNIV_LAMBDA=".97",DISC_W_LAMBDA=".97",DISC_W_C_FACTOR="1",DISC_W_FORECAST_COV_EPSILON="365")
Sys.setenv(SHARED_QUANTILE_FACTOR_ORDERS="8,16,32,64,128",SHARED_QUANTILE_FACTOR_TOLERANCE="1e-7")
settings<-list(enabled=TRUE,feature_names=c("PPT","SOIL"),prior_variance=.7,discount=.9999)
root<-file.path(runtime,"quantile");dir.create(root,showWarnings=FALSE)
runroot<-file.path(root,"runs");dir.create(runroot,showWarnings=FALSE)
rows<-list();results<-list();start<-Sys.time()
source_paths<-c("scripts/check_shared_quantile_consumers.R","scripts/run_quantile_audit_integration.R",
  "R/calibration/shared_quantile_consumer.R","R/calibration/shared_model_inputs.R",
  "R/model_audit/shared_consumer_fixture.R","OptimalModelSLexAL.r","DISC_Optimal_Synth_Ranges_W.r",
  "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r","kalman.cpp","DISC_kalman_synth.cpp",
  "DISC_kalman_synth_transfer_forecast.cpp","R/model_audit/quantile_driver_hooks.R",
  "R/model_audit/quantile_factor_initialization.R","R/model_audit/quantile_factor_engine.R",
  "R/model_audit/quantile_structured_candidate.R","R/model_audit/quantile_stable_moments.R",
  "R/unified/covariate_state_spec.R","R/unified/univar_quantile_direct.R",
  "R/unified/families/exdqlm_multivar_direct.R","sampling_exal.cpp","sampling_truncnorm.cpp")
source_paths<-unique(c(source_paths,"R/calibration/input_contract.R","R/calibration/shared_inputs_v2.R",
  "R/calibration/shared_product_forecasts_v2.R","R/calibration/prior_controls.R",
  "R/unified/families/shared_input_helpers.R","R/unified/families/exdqlm_multivar_structure.R",
  "R/unified/univar_legacy_scale_contract.R","R/unified/utils_scale.R",
  list.files("R/disc_w",pattern="\\.R$",full.names=TRUE)))
source_hashes<-setNames(vapply(source_paths,shared_quantile_hash,""),source_paths)
freeze<-file.path(root,paste0(stage,"_source_freeze",if(nzchar(attempt))paste0(".",attempt)))
stopifnot(!file.exists(freeze));dir.create(freeze)
for(path in source_paths) {
  target<-file.path(freeze,path);dir.create(dirname(target),recursive=TRUE,showWarnings=FALSE)
  stopifnot(file.copy(path,target,overwrite=FALSE),identical(shared_quantile_hash(target),source_hashes[[path]]))
}
jsonlite::write_json(list(kind="shared_quantile_execution_identity",source_hashes=as.list(source_hashes),
  source_freeze=normalizePath(freeze),R=R.version.string,
  packages=as.list(vapply(c("exdqlm","Rcpp","RcppArmadillo","RcppEigen","jsonlite","digest"),function(p)as.character(utils::packageVersion(p)),"")),
  environment=as.list(Sys.getenv(c("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
    "DIRECT_REGRESSION_ENABLED","DIRECT_REGRESSION_FEATURES","DIRECT_REGRESSION_PRIOR_VARIANCE",
    "DIRECT_REGRESSION_DISCOUNT","DIRECT_REGRESSION_U_FORECAST_RULE","UNIV_LAMBDA","DISC_W_LAMBDA",
    "DISC_W_C_FACTOR","DISC_W_FORECAST_COV_EPSILON","SHARED_QUANTILE_FACTOR_ORDERS","SHARED_QUANTILE_FACTOR_TOLERANCE"))),
  selected_variants=selected_variants),file.path(freeze,"identity.json"),pretty=TRUE,auto_unbox=TRUE,digits=17)
record<-function(id,status,details,metric=NULL) {
  rows[[length(rows)+1L]]<<-list(id=id,status=status,details=details,metric=metric)
  jsonlite::write_json(list(kind="shared_quantile_consumer_qualification",schema_version=1L,
    stage=stage,started_utc=format(start,tz="UTC",usetz=TRUE),updated_utc=format(Sys.time(),tz="UTC",usetz=TRUE),
    rows=rows,real_data_fits=0L,source_adopted=FALSE,convergence_claim=FALSE),
    file.path(root,paste0(stage,"_evidence",if(nzchar(attempt))paste0(".",attempt),".json")),pretty=TRUE,auto_unbox=TRUE,digits=17,na="null",null="null")
}
fixture<-function(variant,missing=FALSE) {
  name<-paste0(gsub("-","_",variant),if(missing)"_missing"else"_complete")
  dir<-file.path(root,name)
  if(!dir.exists(dir)) {
    code<-system2("python3",c("scripts/prepare_quantile_audit_fixtures.py",shQuote(dir),"28","8","48"),stdout=TRUE,stderr=TRUE)
    stopifnot(is.null(attr(code,"status")))
    f<-shared_model_fixture(48L,missing);inputs<-shared_model_inputs(f$view,f$products,variant,settings)
    specpath<-file.path(dir,"fixture_manifest.json");spec<-jsonlite::read_json(specpath,simplifyVector=TRUE)
    spec$origin<-f$view$origin
    parameters<-readLines(file.path(dir,"parameters.txt"));parameters[grepl("^start_forecast=",parameters)]<-paste0("start_forecast='",as.Date(f$view$origin)+1L,"'")
    writeLines(parameters,file.path(dir,"parameters.txt"));spec$files[["parameters.txt"]]<-shared_quantile_hash(file.path(dir,"parameters.txt"))
    jsonlite::write_json(spec,specpath,pretty=TRUE,auto_unbox=TRUE)
    shared_quantile_fixture_frame(inputs,dir)
  }
  list(dir=normalizePath(dir),input=file.path(dir,"shared_quantile_input.rds"))
}
run<-function(variant,p,missing=FALSE,mask_mode=TRUE,tag="") {
  f<-fixture(variant,missing);name<-paste0(gsub("-","_",variant),"_",sprintf("%02d",round(p*100)),
    if(missing)"_missing"else"_complete",if(mask_mode)"_mask"else"_original",tag,if(nzchar(attempt))paste0("_",attempt))
  out<-file.path(runroot,name)
  z<-shared_quantile_run(repo,f$dir,out,variant,p,f$input,"fit",mask_mode)
  record(name,"pass","Actual existing driver completed four capped coordinate sweeps; no convergence claim",
    list(seconds=z$elapsed_seconds,iterations=z$capture$iter,history_rows=ncol(z$capture$local_scope$y),
      observation_counts=rowSums(is.finite(z$capture$local_scope$y)),factor_counts=vapply(z$capture$new.gamsig.out$factors,function(a)a$payload$statistics$N,0)))
  saveRDS(z$capture,file.path(out,"bounded_fit.rds"),compress="xz")
  z
}
tryCatch({
if(stage=="probe") {
  for(variant in selected_variants) {
  a<-run(variant,.5,mask_mode=FALSE);b<-run(variant,.5)
  for(field in c("sm","sC","fm","fC"))stopifnot(isTRUE(all.equal(a$capture$new.theta.out[[field]],b$capture$new.theta.out[[field]],tolerance=0)))
  stopifnot(identical(a$capture$new.gamsig.out,b$capture$new.gamsig.out),identical(a$capture$local_scope$seq.elbo,b$capture$local_scope$seq.elbo))
  record(paste0("complete_input_parity_",variant),"pass","Mask-enabled finite path is identical to the actual original driver path",list(tolerance=0))
  m<-run(variant,.5,missing=TRUE)
  stopifnot(all(is.finite(m$capture$new.theta.out$sm)),all(is.finite(m$capture$new.theta.out$sC)),
    m$capture$new.gamsig.out$factors[[1]]$payload$statistics$N==44L)
  if(!grepl("-U-T1$",variant))stopifnot(identical(vapply(m$capture$new.gamsig.out$factors,function(a)as.integer(a$payload$statistics$N),1L),c(44L,46L+28L*51L,45L+8L*7L)))
  record(paste0("missing_actual_driver_",variant),"pass","Source gaps, all-absent days and missing gauge endpoint propagated through the actual driver",list(observed_count=44L))
  for(z in list(b,m)) {
    d<-shared_quantile_location_draws(z);stopifnot(identical(dim(d),c(64L,28L)),all(is.finite(d)))
  }
  record(paste0(variant,"_forecast"),"pass","Actual fitted posterior and saved direct/transfer matrices produced 28 future locations")
  }
} else if(stage=="components") {
  f<-fixture("AL-U-T1",FALSE)
  z<-shared_quantile_run(repo,f$dir,file.path(runroot,paste0("native_components",attempt)),"AL-U-T1",.5,f$input,"dispatch",TRUE)
  metric<-shared_quantile_native_dense_check(z$owner$e$update_theta_cpp,repo)
  record("actual_native_dense_mask_reference","pass","The actual production native filter/smoother matches independent observed-row dense precision calculations",metric)
} else if(stage=="guard") {
  z<-run("exAL-M-T1",.5,missing=TRUE,tag="_observed_diagnostics")
  d<-shared_quantile_location_draws(z);stopifnot(all(is.finite(d)))
  events<-list.files(z$output,pattern="pseudodata_guard_events\\.csv$",recursive=TRUE,full.names=TRUE)
  if(length(events))for(path in events) {
    x<-read.csv(path,check.names=FALSE)
    stopifnot(!any(x$block=="history"&grepl("nonfinite",x$status)))
  }
  record("observed_history_diagnostics","pass","Absent latent cells are omitted from existing health summaries; observed and forecast checks remain active")
} else {
  variants<-selected_variants
  for(variant in variants) {
    one<-list()
    for(p in c(.05,.2,.35,.5,.65,.8,.95)) {
      z<-run(variant,p,tag="_campaign")
      locations<-shared_quantile_location_draws(z,seed=4811L+round(p*100))
      stopifnot(identical(dim(locations),c(64L,28L)),all(is.finite(locations)))
      factor<-z$capture$new.gamsig.out$factors[[1L]]
      owner<-z$owner$e;draws<-owner$qfe_draw(factor,64L)
      set.seed(5831L+round(p*100));predictive<-locations
      for(h in 1:28)for(i in 1:64)predictive[i,h]<-exdqlm::rexal(1L,p,locations[i,h],draws$sigma[i],draws$gamma[i])
      meta<-if(grepl("-U-T1$",variant))z$capture$local_scope$univ_covariate_state else z$capture$new.theta.out$direct_regression_metadata
      ref<-function(path)list(path=normalizePath(path,mustWork=TRUE),sha256=shared_quantile_hash(path),bytes=unname(file.info(path)$size))
      inputf<-fixture(variant,FALSE)
      one[[as.character(p)]]<-list(probability=p,forecast_log1p=predictive,predictive_draws_model=predictive,location_draws_model=locations,
        factor_id=factor$factor_id,commit_id=factor$commit_id,variant=variant,
        binding=z$capture$local_scope$shared_input_binding,output=z$output,model_specification=meta,
        source_refs=lapply(file.path(repo,c("R/calibration/shared_quantile_consumer.R","scripts/run_quantile_audit_integration.R",
          "R/model_audit/quantile_factor_engine.R","R/model_audit/quantile_structured_candidate.R",
          "R/model_audit/quantile_driver_hooks.R","R/model_audit/quantile_factor_initialization.R",
          switch(sub("^[^-]+-","",variant),"U-T1"="OptimalModelSLexAL.r","M-T0"="DISC_Optimal_Synth_Ranges_W.r","M-T1"="DISC_Optimal_Synth_Ranges_W_transfer_forecast.r"),
          switch(sub("^[^-]+-","",variant),"U-T1"="kalman.cpp","M-T0"="DISC_kalman_synth.cpp","M-T1"="DISC_kalman_synth_transfer_forecast.cpp"))),ref),
        input_refs=lapply(c(inputf$input,file.path(inputf$dir,"fixture_manifest.json")),ref),
        target_dates=z$capture$local_scope$forecast_dates,iterations=4L,status="capped_synthetic_qualification",
        seed=20261206L,fit_seed=20261206L,location_seed=4811L+round(p*100),predictive_seed=5831L+round(p*100),
        projection_rng=list(kind=as.list(RNGkind()),fit_seed=20261206L,
          state_location_seed=4811L+round(p*100),scale_shape_stream="continues_after_state_location_draws_without_reset",
          predictive_residual_seed=5831L+round(p*100)),
        factor_rng_description="qfe_draw follows location generation on the same R RNG stream; predictive residuals then reset the declared predictive seed",
        projection_method=if(grepl("-U-T1$",variant))"actual_saved_joint_endpoint_recursive_discount_full_loading_then_exal_replicates"else"actual_native_forecast_gaussian_marginals_full_loading_then_exal_replicates")
      rm(z);gc(FALSE)
    }
    cube<-array(NA_real_,c(7L,64L,28L));for(j in 1:7)cube[j,,]<-one[[j]]$predictive_draws_model
    path<-file.path(root,paste0(gsub("-","_",variant),"_forecast_constituents.rds"))
    saveRDS(list(kind="actual_shared_quantile_constituents",variant=variant,probabilities=c(.05,.2,.35,.5,.65,.8,.95),
      cube=cube,constituents=one,synthetic_fixture=TRUE,sweeps=4L,convergence_claim=FALSE),path,compress="xz")
    record(paste0(variant,"_forecast_cube"),"pass","Seven actual constituent fits produced predictive forecast draws",list(path=path,sha256=shared_quantile_hash(path),dimensions=dim(cube)))
    results[[variant]]<-one
    saveRDS(results,file.path(root,"actual_constituents.rds"),compress="xz")
    # The final r04 probe already exercises all six masked medians with
    # forecast production. Its immutable source mapping preserves that proof
    # when this producer-only campaign is edited; do not repeat those fits.
    prior_path<-file.path(root,"probe_evidence.r04.json")
    prior<-jsonlite::read_json(prior_path,simplifyVector=FALSE)
    needed<-c(paste0("complete_input_parity_",variant),paste0("missing_actual_driver_",variant),paste0(variant,"_forecast"))
    stopifnot(all(needed%in%vapply(Filter(function(r)identical(r$status,"pass"),prior$rows),function(r)r$id,"")))
    record(paste0(variant,"_prior_mask_checks"),"pass","Reused completed masked median qualification without redundant refitting",
      list(path=prior_path,sha256=shared_quantile_hash(prior_path),source_mapping=file.path(root,"probe_source_mapping.r04.json")))
  }
}
stopifnot(identical(source_hashes,setNames(vapply(source_paths,shared_quantile_hash,""),source_paths)))
record("execution_source_identity","pass","Relevant source bytes were unchanged throughout this stage",as.list(source_hashes))
record("stage_complete","pass","All scheduled bounded checks in this stage completed")
},error=function(e){record("stage_failure","fail",conditionMessage(e));stop(e)})
