#!/usr/bin/env Rscript
# AST adapter: statistical expressions/loop unchanged, fixture I/O and captures explicit.
args0 <- commandArgs(TRUE)
stopifnot(length(args0)>=5L)
route <- args0[[1]]; family <- args0[[2]]; phase <- args0[[3]]
fixture <- normalizePath(args0[[4]]); out <- args0[[5]]
p0 <- if(length(args0)>=6L) as.numeric(args0[[6]]) else .5
policy <- if(length(args0)>=7L) args0[[7]] else "short"
factor_mode <- if(length(args0)>=8L) args0[[8]] else "legacy"
diagnostic_manifest <- Sys.getenv("MODEL_REAL_DIAGNOSTIC_MANIFEST", "")
diagnostic_mode <- nzchar(diagnostic_manifest)
iteration_monitor <- identical(Sys.getenv("QUANTILE_ITERATION_MONITOR", "false"),"true")
input_manifest_path <- file.path(fixture, if(diagnostic_mode) "driver_manifest.json" else "fixture_manifest.json")
if(diagnostic_mode) {
  source(file.path(getwd(), "R/calibration/real_diagnostic.R"), local=TRUE)
  diagnostic_context <- qd_driver_context(diagnostic_manifest, fixture, route, family, p0)
  stopifnot(phase=="fit", factor_mode=="structured_ig", !identical(policy,"short"))
  if(qd_extension_campaign(diagnostic_context$configuration) || qd_covariance_campaign(diagnostic_context$configuration)) {
    expected_policy <- qd_checked(diagnostic_context$configuration$route_policies[[diagnostic_context$variant]])
    stopifnot(identical(normalizePath(policy),expected_policy))
  }
}
capture_mode <- Sys.getenv("MODEL_AUDIT_CAPTURE_MODE", "full")
stopifnot(capture_mode %in% c("full", "compact"))
stopifnot(factor_mode %in% c("legacy", "structured_ig"))
stopifnot(route %in% c("U","drop","keep"),family %in% c("al","exal"),phase %in% c("dispatch","fit","sample"))
dir.create(out,recursive=TRUE,showWarnings=FALSE); out <- normalizePath(out)
stopifnot(requireNamespace("jsonlite",quietly=TRUE))
rows <- list(); warnings_seen <- character(); substitutions <- list()
record <- function(id,status,detail,metric=NULL) {
  rows[[length(rows)+1L]] <<- list(id=id,status=status,scope=paste(route,family,phase,policy),detail=detail,metric=metric)
  jsonlite::write_json(list(rows=rows,warnings=warnings_seen),file.path(out,"evidence.json"),pretty=TRUE,auto_unbox=TRUE,null="null",na="null")
}
sha <- function(path) strsplit(system2("sha256sum",shQuote(path),stdout=TRUE)," ")[[1]][1]
origin <- jsonlite::read_json(input_manifest_path)$origin
common <- c(ENVIRONMETRICS_LIBS_ONLY="1",UNIFIED_LEGACY_FIT_INPUT_SCALE="log1p_cms",
            QUANTILE_SCALE_FACTOR_MODE=factor_mode,QUANTILE_FACTOR_SCOPE=if(diagnostic_mode)"diagnostic_real"else"synthetic",
            QUANTILE_SYNTHETIC_MANIFEST=if(diagnostic_mode)""else input_manifest_path,
            DISC_BASE_SEED="20261206",UNIV_BASE_SEED="20261206",UNIV_SEED="20261206",
            UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL="log1p_cms",UNIFIED_TRANSFORM_POLICY="log1p_only",
            UNIFIED_COVARIATE_FEATURES_CSV=file.path(fixture,"features.csv"))
env <- c(common,UNIV_PARAMETERS_TXT=file.path(fixture,"parameters.txt"),UNIV_USGS_DAILY_CSV=file.path(fixture,"usgs.csv"),
         UNIV_COV1_ELI_CSV=file.path(fixture,"eli.csv"),UNIV_COV2_ONI_CSV=file.path(fixture,"oni.csv"),
         UNIV_NWS_FORECAST_CSV=file.path(fixture,"nws.csv"),UNIV_GLOFAS_FORECAST_CSV=file.path(fixture,"glofas.csv"),
         UNIV_PPT_CSV=file.path(fixture,"ppt.csv"),UNIV_SOIL_CSV=file.path(fixture,"soil.csv"),UNIV_PCA_CSV=file.path(fixture,"pca.csv"),
         UNIV_RETROS_CSV=file.path(fixture,"retros.csv"),UNIV_USE_PREV="FALSE",UNIV_CUTOFF_DATE=origin,
         UNIV_N_SAMP="64",UNIV_LIKELIHOOD_MODE=family,UNIV_SIMS_ENABLED=as.character(phase=="sample"),
         UNIFIED_UNIV_RDATA_OUT=file.path(out,"fit.RData"),
         DISC_W_PARAMETERS_PATH=file.path(fixture,"parameters.txt"),DISC_W_COV1_PATH=file.path(fixture,"eli.csv"),
         DISC_W_COV2_PATH=file.path(fixture,"oni.csv"),DISC_W_NWS_PATH=file.path(fixture,"nws.csv"),
         DISC_W_GLOFAS_PATH=file.path(fixture,"glofas.csv"),DISC_W_PRISM_PATH=file.path(fixture,"ppt.csv"),
         DISC_W_SOIL_PATH=file.path(fixture,"soil.csv"),DISC_W_PCA_PATH=file.path(fixture,"pca.csv"),
         DISC_W_RETROS_PATH=file.path(fixture,"retros.csv"),DISC_W_OUTPUT_DIR=out,DISC_USE_PREV="FALSE",
         DISC_W_CUTOFF_DATE=origin,DISC_W_N_SAMP="64",DISC_W_LIKELIHOOD_MODE=family,
         DISC_W_SIMS_ENABLED=as.character(phase=="sample"),DISC_W_POST_SAVE_OBJECTIVE_ENABLED="FALSE",DISC_W_POST_SAVE_JSD_ENABLED="FALSE",
         DISC_W_FORECAST_TRANSFER_MODE=route)
if(policy=="short") {
  env <- c(env,UNIV_GAMSIG_MAX_ITER="4",UNIV_GAMSIG_MIN_TOTAL_ITERS="4",
                           DISC_GAMSIG_MAX_ITER="4",DISC_GAMSIG_FREEZE_ITERS="0",DISC_GAMSIG_MIN_UPDATE_ITERS="4",DISC_GAMSIG_MIN_TOTAL_ITERS="4")
} else {
  stopifnot(file.exists(policy))
  imported <- unlist(jsonlite::read_json(policy)); env <- c(env,imported)
}
# Predeclare stable diagnostic discounts without claiming forecast-performance guarantees.
for(prefix in c("UNIV_","DISC_W_")) for(nm in c("DF_T","DF_S1","DF_S2","DF_S67","DF_DISCREP","DF_TRANS","DF_COVS"))
  env[paste0(prefix,nm)] <- "0.9999"
do.call(Sys.setenv,as.list(env)); RNGkind("Mersenne-Twister","Inversion","Rejection");set.seed(20261206)
script <- c(U="OptimalModelSLexAL.r",drop="DISC_Optimal_Synth_Ranges_W.r",keep="DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")[[route]]
root <- normalizePath(getwd()); original <- parse(script,keep.source=FALSE)
e <- new.env(parent=globalenv())
if(diagnostic_mode && qd_covariance_campaign(diagnostic_context$configuration))
  e$.audit_qcov_real_guard <- function(Tn)qd_covariance_guard(Tn,diagnostic_context)
# Production helpers use source()'s global default. Map that shared owner into
# this isolated script environment, while preserving explicitly local sourcing.
e$source <- function(file,local=FALSE,...) {
  target <- if(is.environment(local)) local else if(isTRUE(local)) parent.frame() else e
  ans <- base::source(file,local=target,...)
  if(diagnostic_mode && basename(file)=="quantile_driver_hooks.R") {
    # A separate, identity-bound diagnostic guard. The old synthetic guard and
    # all factor mathematics remain unchanged in their original module.
    e$qph_guard <- function(history_rows, route) qd_factor_guard(history_rows, route, diagnostic_context)
  }
  if(nzchar(shared_input_path) && basename(file)=="quantile_driver_hooks.R") {
    e$.shared_original_qfe_update <- e$qfe_update
    e$.shared_original_qsc_as_legacy <- e$qsc_as_legacy
    e$qsc_as_legacy <- function(factor,allow_inconclusive=FALSE) {
      if(!isTRUE(factor$converged))saveRDS(factor,file.path(out,"unconverged_factor_diagnostic.rds"),compress="xz")
      e$.shared_original_qsc_as_legacy(factor,allow_inconclusive)
    }
    e$qfe_update <- function(...) {
      args<-list(...)
      if(is.null(args$orders))args$orders<-shared_factor_orders
      if(is.null(args$tolerance))args$tolerance<-shared_factor_tolerance
      summary<-args[intersect(names(args),c("nn","p0","bounds","prior_bounds","family","source_id","iteration","orders","tolerance","Climate_Center"))]
      if(iteration_monitor)summary$phase<-e$.audit_phase
      cat(jsonlite::toJSON(summary,auto_unbox=TRUE,digits=17,null="null"),"\n",file=file.path(out,"factor_coordinate_calls.jsonl"),append=TRUE)
      tryCatch(do.call(e$.shared_original_qfe_update,args),error=function(err) {
        saveRDS(args,file.path(out,"failed_factor_coordinate_arguments.rds"),compress="xz")
        stop(err)
      })
    }
  }
  if(isTRUE(shared_mask_mode) && basename(file)=="quantile_driver_hooks.R") {
    e$.shared_original_qph_update <- e$qph_update_from_driver
    e$.shared_original_qph_initialize <- e$qph_initialize_bundle
    e$qph_update_from_driver <- function(frame,route,p0,bounds,prior_bounds=bounds)
      e$shared_quantile_mask_factor_update(frame,route,p0,bounds,prior_bounds)
    e$qph_initialize_bundle <- function(bundle,frame,route)
      e$shared_quantile_mask_initialize(bundle,frame,route)
  }
  ans
}
substitutions[[length(substitutions)+1L]] <- list(path="helper_source_owner",kind="isolated_equivalent_of_script_global_environment")
e$.audit_phase <- "initialization"; e$.audit_scale_factors <- list()
e$.audit_set_phase <- function(label) e$.audit_phase <- label
e$.audit_record_factor <- function(factor,source,iteration) {
  key <- paste(e$.audit_phase,source,sep="/")
  e$.audit_scale_factors[[key]] <- list(source=source,iteration=iteration,factor=factor)
  invisible(NULL)
}
e$commandArgs <- function(trailingOnly=FALSE) if(trailingOnly) c(as.character(p0),"20261206") else base::commandArgs(FALSE)
shared_input_path <- Sys.getenv("SHARED_QUANTILE_INPUT_RDS", "")
shared_mask_mode <- identical(Sys.getenv("SHARED_QUANTILE_MASK_MODE", "disabled"),"exact_observed")
stopifnot(!shared_mask_mode || nzchar(shared_input_path))
shared_input_calls <- 0L
shared_factor_orders <- as.integer(strsplit(Sys.getenv("SHARED_QUANTILE_FACTOR_ORDERS","8,16,32,64,128"),",",fixed=TRUE)[[1L]])
shared_factor_tolerance <- as.numeric(Sys.getenv("SHARED_QUANTILE_FACTOR_TOLERANCE","1e-7"))
stopifnot(length(shared_factor_orders)>=2L,!anyNA(shared_factor_orders),
  all(shared_factor_orders>=2L),all(diff(shared_factor_orders)>0L),max(shared_factor_orders)<=256L,
  length(shared_factor_tolerance)==1L,is.finite(shared_factor_tolerance),shared_factor_tolerance>0)
if (nzchar(shared_input_path)) {
  # The opt-in adapter changes only the already separate data-loading call.
  # Its object must be part of the same hash-checked synthetic fixture.
  shared_input_path <- normalizePath(shared_input_path, mustWork=TRUE)
  fixture_spec <- jsonlite::read_json(input_manifest_path, simplifyVector=TRUE)
  expected_hash <- if(diagnostic_mode) fixture_spec$files[[basename(shared_input_path)]]$sha256 else
    unname(fixture_spec$files[[basename(shared_input_path)]])
  stopifnot(identical(dirname(shared_input_path), fixture),
    basename(shared_input_path) %in% names(fixture_spec$files),
    identical(sha(shared_input_path), expected_hash))
  shared_input <- readRDS(shared_input_path)
  stopifnot(identical(shared_input$kind,if(diagnostic_mode)"shared_quantile_real_diagnostic_input_v1"else"shared_quantile_synthetic_input"),
    is.list(shared_input$legacy_frame), identical(shared_input$synthetic_fixture,!diagnostic_mode))
  if(diagnostic_mode)stopifnot(identical(shared_input$input_binding,diagnostic_context$input_binding))
  e$.audit_shared_inputs <- function(...) list(legacy_frame=shared_input$legacy_frame)
  Sys.setenv(CALIBRATION_INPUT_SPEC=shared_input_path)
  substitutions[[length(substitutions)+1L]]<-list(kind="explicit_shared_factor_quadrature_refinement",
    orders=shared_factor_orders,tolerance=shared_factor_tolerance,unconverged_factor_override=FALSE)
  if(shared_mask_mode)base::source(file.path(root,"R/calibration/shared_quantile_consumer.R"),local=e)
}
e$.audit_cpp <- function(original_path) {
  pinned <- file.path(root,basename(original_path)); stopifnot(file.exists(pinned))
  abi <- Sys.getenv("MODEL_AUDIT_NATIVE_BUILD_KEY", "")
  if(nzchar(abi)) stopifnot(grepl("^[a-f0-9]{64}$",abi))
  cache <- file.path(dirname(out),"native_cache",paste0(basename(pinned),"_",sha(pinned),if(nzchar(abi))paste0("_",abi)else""))
  dir.create(cache,recursive=TRUE,showWarnings=FALSE)
  Rcpp::sourceCpp(pinned,env=e,cacheDir=cache,rebuild=FALSE)
  if(shared_mask_mode)for(name in c("update_theta_cpp","DISC_update_theta_synth_cpp_W"))
    if(exists(name,e,inherits=FALSE)) {
      original_fn <- get(name,e,inherits=FALSE)
      if(!isTRUE(attr(original_fn,"shared_mask_wrapped"))) {
        wrapped <- e$shared_quantile_wrap_native(original_fn)
        attr(wrapped,"shared_mask_wrapped") <- TRUE
        assign(name,wrapped,e)
      }
    }
}
if(iteration_monitor) {
  stopifnot(phase=="fit", factor_mode=="structured_ig", nzchar(shared_input_path))
  if(diagnostic_mode)stopifnot(qd_observed_campaign(diagnostic_context$configuration))
  base::source(file.path(root,"R/calibration/quantile_iteration_monitor.R"),local=e)
  checkpoints<-as.integer(strsplit(Sys.getenv("QUANTILE_ITERATION_CHECKPOINTS","150,200,300"),",",fixed=TRUE)[[1L]])
  stopifnot(!anyNA(checkpoints),all(checkpoints>=1L),max(checkpoints)<=300L)
  e$.qim_monitor<-e$qim_new(route,p0,out,checkpoints,
    get0(".iteration_predict",environment(),inherits=TRUE))
}
checkpoint_callback<-get0(".iteration_checkpoint",environment(),inherits=TRUE)
if(is.function(checkpoint_callback))stopifnot(!diagnostic_mode,iteration_monitor,phase=="fit",
  jsonlite::read_json(input_manifest_path)$history_rows==48L)
e$.audit_checkpoint<-function(label,frame) {
  if(is.function(checkpoint_callback))e$qim_preserve_rng(function()
    checkpoint_callback(label,frame,e,e$.qim_body,e$.qim_monitor))
}
e$.audit_local_nwis <- function(...) {
  x <- read.csv(file.path(fixture,"usgs.csv")); x$Date <- as.Date(x$Date)
  data.frame(Date=x$Date,X_00060_00003=x$discharge_cms/.0283168466)
}
e$.audit_capture <- function(label,ee) {
  if(label=="initialization")e$.audit_checkpoint(label,ee)
  if(iteration_monitor && label=="loop_exit")e$.qim_frame<-ee
  names0 <- c("TT","TT_sub","J","p","ppx","iter","max_iter","gamsig_update_iters","FLAG","ELBO","seq.elbo",
              "new.theta.out","new.gamsig.out","new.uts.out","new.sts.out","new.uts.out_f","new.sts.out_f",
              "new.covs_list","GG","FF","X","X_f","ranges","num_mem","delta",".Random.seed")
  payload <- setNames(lapply(names0,function(nm)get0(nm,envir=ee,inherits=TRUE)),names0)
  # Retain the complete small numerical scope for independent coordinate/state
  # refreshes. Functions/environments are excluded; no fitted object is imported.
  scope <- mget(ls(envir=ee,all.names=TRUE),envir=ee,inherits=FALSE)
  scope <- scope[vapply(scope,function(x)is.atomic(x)||is.list(x),FALSE)]
  scope <- scope[!startsWith(names(scope),".audit")]
  if(capture_mode=="compact") scope <- scope[intersect(names(scope),c("ranges","num_mem","y","PriorGamma","PriorSigma",
    "samp.gamma","samp.sigma","samp.sts","samp.uts","samp.sts_ens","samp.uts_ens","result","result_retro","result_forecast"))]
  payload$local_scope <- scope
  payload$effective_environment <- as.list(env)
  resolved <- list()
  for(owner in list(ee,parent.env(ee))) {
    keys <- ls(owner,all.names=TRUE)
    keys <- keys[grepl("^(DISC_GAMSIG_|DISC_W_|UNIV_)|likelihood|strict",keys,ignore.case=TRUE)]
    for(key in keys) if(is.null(resolved[[key]])) {
      value <- get(key,envir=owner,inherits=FALSE)
      if(is.atomic(value)||is.list(value)) resolved[[key]] <- value
    }
  }
  payload$effective_policy <- resolved
  payload$rng_kind <- RNGkind()
  payload$native_rng_states <- setNames(lapply(c("get_sampling_exal_state","get_sampling_truncnorm_state"),function(nm) {
    getter <- get0(nm,envir=e,inherits=FALSE)
    if(is.function(getter)) getter() else NULL
  }),c("exal","truncnorm"))
  payload$scale_factor_captures <- e$.audit_scale_factors
  saveRDS(payload,file.path(out,paste0(label,".rds")))
  assign(".audit_latest",payload,envir=e)
}
count_cpp <- 0L; count_nwis <- 0L; main_loops <- 0L; changed <- list()
rewrite <- function(x,path="top") {
  if(!is.call(x) && !is.expression(x)) return(x)
  if(is.call(x)) {
    head <- paste(deparse(x[[1]],width.cutoff=500),collapse="")
    if (nzchar(shared_input_path) && head==".calibration_input_env$calibration_quantile_load_opt_in") {
      shared_input_calls <<- shared_input_calls+1L
      substitutions[[length(substitutions)+1L]] <<- list(path=path,
        kind=if(diagnostic_mode)"hash_checked_real_diagnostic_input_frame"else"hash_checked_synthetic_shared_input_frame", input_sha256=sha(shared_input_path))
      return(quote(.audit_shared_inputs()))
    }
    if(shared_mask_mode && head=="colMeans" && length(x)==2L && identical(x[[2]],as.name("y")))
      return(quote(shared_quantile_observed_col_means(y)))
    if(head=="Rcpp::sourceCpp") {
      count_cpp <<- count_cpp+1L
      substitutions[[length(substitutions)+1L]] <<- list(path=path,kind="pinned_native_path_and_cache",original=paste(deparse(x),collapse=" "))
      return(as.call(list(as.name(".audit_cpp"),x[[2]])))
    }
    if(head=="dataRetrieval::readNWISdv") {
      count_nwis <<- count_nwis+1L
      substitutions[[length(substitutions)+1L]] <<- list(path=path,kind="offline_gauge_fixture",original=paste(deparse(x),collapse=" "))
      return(quote(.audit_local_nwis()))
    }
    if(head=="requireNamespace" && length(x)>=2L && identical(x[[2]],"dataRetrieval")) {
      substitutions[[length(substitutions)+1L]] <<- list(path=path,kind="offline_fixture_requires_no_network_package")
      return(TRUE)
    }
    if(head %in% c("save_variables","disc_w_save_state")) {
      substitutions[[length(substitutions)+1L]] <<- list(path=path,kind="capture_actual_post_sampling_scope_after_save")
      return(as.call(list(as.name("{"),x,quote(.audit_capture("after_sampling",environment())))))
    }
    if(head=="function") return(x) # Preserve closure bodies until their exact owner is selected below.
  }
  if(shared_mask_mode && is.call(x) && length(x)==3L &&
      is.symbol(x[[1]]) && as.character(x[[1]])%in%c("<-","=") &&
      is.symbol(x[[2]]) && is.call(x[[3]]) && identical(x[[3]][[1]],as.name("function"))) {
    name<-as.character(x[[2]])
    if(name%in%c("update_sts","update_uts"))return(as.call(list(as.name("{"),x,
      substitute(NAME<-shared_quantile_wrap_latent(NAME,LABEL),list(NAME=as.name(name),LABEL=name)))))
    if(name=="dlm_df")return(as.call(list(as.name("{"),x,quote(dlm_df<-shared_quantile_wrap_initial_filter(dlm_df)))))
    if(name=="disc_w_check_pseudodata_guard")return(as.call(list(as.name("{"),x,
      quote(disc_w_check_pseudodata_guard<-shared_quantile_wrap_pseudodata_guard(disc_w_check_pseudodata_guard)))))
  }
  for(i in seq_along(x)) if((i>1L || is.expression(x)) && (is.call(x[[i]]) || is.expression(x[[i]]))) {
    x[[i]] <- rewrite(x[[i]],paste0(path,"/",i))
  }
  if(is.call(x) && is.symbol(x[[1]]) && as.character(x[[1]]) %in% c("<-","=") && identical(x[[2]],as.name("gamsig.dummy"))) {
    substitutions[[length(substitutions)+1L]] <<- list(path=path,kind="capture_returned_scale_factor_without_changing_assignment")
    return(as.call(list(as.name("{"),x,quote(.audit_record_factor(gamsig.dummy,j,iter)))))
  }
  x
}
adapt_body <- function(body) {
  stopifnot(identical(body[[1]],as.name("{")))
  outbody <- list(as.name("{"))
  for(i in 2:length(body)) {
    x <- body[[i]]
    # Leave nested statistical helper functions intact; narrowly replace the NWIS site if present.
    x <- rewrite(x,paste0("objective/",i))
    main <- is.call(x) && identical(x[[1]],as.name("while")) && grepl("FLAG",paste(deparse(x[[2]]),collapse=""),fixed=TRUE)
    if(main) {
      if(shared_mask_mode) {
        statements<-as.list(x[[3]])[-1L]
        assignment<-function(v) is.call(v)&&length(v)==3L&&is.symbol(v[[1]])&&as.character(v[[1]])%in%c("<-","=")&&identical(v[[2]],as.name("elbo"))
        start<-which(vapply(statements,function(v)assignment(v)&&identical(v[[3]],0),FALSE))
        end<-which(vapply(statements,function(v)assignment(v)&&is.call(v[[3]])&&identical(v[[3]][[1]],as.name("/")),FALSE))
        stopifnot(length(start)==1L,length(end)==1L,end>start)
        original_objective<-as.call(c(list(as.name("{")),statements[start:end]))
        replacement<-substitute(if(all(is.finite(y))) ORIGINAL else elbo<-shared_quantile_observed_objective(environment(),ROUTE),
          list(ORIGINAL=original_objective,ROUTE=route))
        statements<-c(statements[seq_len(start-1L)],list(replacement),statements[seq.int(end+1L,length(statements))])
        x[[3]]<-as.call(c(list(as.name("{")),statements))
        substitutions[[length(substitutions)+1L]]<-list(kind="explicit_observed_objective_missing_only",route=route)
      }
      if(iteration_monitor) {
        e$.qim_body<-x[[3L]]
        if(e$.qim_monitor$policy$mode=="scaled_map_v1")x[[2L]]<-quote(.qim_monitor$continue(environment()))
        x[[3L]]<-as.call(c(as.list(x[[3L]]),list(quote(.qim_monitor$end(environment())))))
        if(is.function(checkpoint_callback))x[[3L]]<-as.call(c(as.list(x[[3L]]),
          list(quote(.audit_checkpoint("iteration",environment())))))
        outbody<-c(outbody,list(quote(.qim_monitor$start(environment()))))
        substitutions[[length(substitutions)+1L]]<-list(kind="iteration_observation_and_explicit_stopping_policy",
          equations_changed=FALSE,stopping_policy=e$.qim_monitor$policy$mode)
      }
      main_loops <<- main_loops+1L
      outbody <- c(outbody,list(quote(.audit_capture("initialization",environment())),quote(.audit_set_phase("loop"))))
      if(phase=="dispatch") {outbody <- c(outbody,list(quote(return(invisible(NULL))))); break}
    }
    if(route=="U" && is.call(x) && identical(x[[1]],as.name("<-")) && identical(x[[2]],as.name("errors"))) {
      substitutions[[length(substitutions)+1L]] <<- list(path=paste0("objective/",i),kind="omit_optional_KL_KDE_after_save")
      outbody <- c(outbody,list(quote(.audit_capture("after_sampling",environment())),quote(return(invisible(NULL)))))
      break
    }
    outbody <- c(outbody,list(x))
    if(main) {
      outbody <- c(outbody,list(quote(.audit_capture("loop_exit",environment())),quote(.audit_set_phase("sampling"))))
      if(phase=="fit") {outbody <- c(outbody,list(quote(return(invisible(NULL))))); break}
    }
  }
  as.call(outbody)
}
adapted <- original
for(i in seq_along(adapted)) {
  x <- adapted[[i]]
  if(is.call(x) && is.symbol(x[[1]]) && as.character(x[[1]]) %in% c("<-","=") && identical(x[[2]],as.name("objective_deltas"))) {
    stopifnot(is.call(x[[3]]) && identical(x[[3]][[1]],as.name("function")))
    x[[3]][[3]] <- adapt_body(x[[3]][[3]])
    adapted[[i]] <- x
  } else adapted[[i]] <- rewrite(x,paste0("top/",i))
}
stopifnot(count_cpp==3L,main_loops==1L,count_nwis==if(route=="U")0L else 1L)
if (nzchar(shared_input_path)) stopifnot(shared_input_calls==1L)
execpath <- file.path(out,"executed_adapter.R"); writeLines(vapply(adapted,function(x)paste(deparse(x,width.cutoff=500),collapse="\n"),""),execpath)
jsonlite::write_json(list(original=script,original_sha256=sha(script),executed_sha256=sha(execpath),substitutions=substitutions,
                         captures=c("initialization","loop_exit","after_sampling"),fixture_sha256=sha(input_manifest_path),
                         real_diagnostic=diagnostic_mode,source_adopted=FALSE),
                     file.path(out,"adapter_manifest.json"),pretty=TRUE,auto_unbox=TRUE)
record("adapter.qualification","pass","Three pinned compilations; one main loop; explicit allowed I/O/capture substitutions")
tryCatch(withCallingHandlers({
  for(x in adapted) eval(x,e)
  cap <- get0(".audit_latest",envir=e)
  if(iteration_monitor && phase=="fit") {
    stopifnot(e$.qim_monitor$rows==cap$iter)
    cat("[iteration_witness_begin] accepted fit remains unchanged\n")
    e$.audit_set_phase("witness")
    e$qim_witness(e$.qim_frame,e$.qim_body,e$.qim_monitor,out)
    e$.qim_frame<-NULL
    cat("[iteration_witness_end] accepted fit remains unchanged\n")
  }
  if(is.null(cap)) stop("No phase capture produced")
  if(phase!="dispatch") {
    stopifnot(!is.null(cap$new.theta.out$sm),all(is.finite(cap$new.theta.out$sm)),
              all(is.finite(cap$new.theta.out$sC)),all(is.finite(cap$new.gamsig.out$E.sigma)),
              all(cap$new.gamsig.out$E.sigma>0),is.finite(cap$iter),cap$iter>=1)
  }
  if(factor_mode=="structured_ig" && phase!="dispatch") {
    initial <- readRDS(file.path(out,"initialization.rds"))
    initial_factors <- initial$new.gamsig.out$factors
    stopifnot(length(initial_factors)==length(cap$new.gamsig.out$E.sigma),
      all(vapply(initial_factors,function(f)f$update_count==0L &&
        identical(f$commit_status,"initialization"),FALSE)))
    record("factor.initialization_identity","pass","Complete history-only starting factors carry zero actual updates")
    e$qph_assert_bundle(cap$new.gamsig.out)
    factors <- cap$new.gamsig.out$factors
    stopifnot(length(factors)==length(cap$new.gamsig.out$E.sigma))
    record("factor.committed_consumption","pass","Every source retains the complete factor used by its consumed moments",
      list(method=factor_mode,factor_ids=vapply(factors,function(f)f$factor_id,""),
        commit_ids=vapply(factors,function(f)f$commit_id,"")))
    if(phase=="sample") {
      loop <- readRDS(file.path(out,"loop_exit.rds"))
      loop_factors <- loop$new.gamsig.out$factors
      stopifnot(identical(cap$new.gamsig.out$sampling_factor_phase,"loop_exit_no_terminal_refresh"),
        identical(cap$new.gamsig.out$sampled_factor_ids,vapply(loop_factors,function(f)f$factor_id,"")),
        identical(cap$new.gamsig.out$sampled_commit_ids,vapply(loop_factors,function(f)f$commit_id,"")))
      for(key in c("new.sts.out","new.uts.out","new.sts.out_f","new.uts.out_f"))
        stopifnot(identical(cap[[key]]$sampling_parameters,loop[[key]]$sampling_parameters))
      record("factor.sampling_identity","pass","Sampling retained the loop-exit factor and performed no terminal factor refresh")
    }
  }
  record(paste0("route.",phase),"pass","Actual legacy initialization/loop route exercised; completion is not a posterior-accuracy claim",
         list(history_rows=cap$TT,iterations=cap$iter,update_count=cap$gamsig_update_iters,state_dim=dim(cap$new.theta.out$sm)))
  if(phase=="sample") {
    files <- list.files(out,pattern="\\.RData$",full.names=TRUE);stopifnot(length(files)>0L)
    z <- new.env(parent=baseenv()); saved <- load(files[[1]],z)
    record("route.save_reload","pass","Actual save branch produced a reloadable object; payload sufficiency separately recorded",list(names=saved))
    if(factor_mode=="structured_ig") {
      key <- saved[grepl("^new.gamsig.out_",saved)]
      stopifnot(length(key)==1L)
      restored <- get(key,z,inherits=FALSE)
      e$qph_assert_bundle(restored)
      stopifnot(identical(restored$factors,cap$new.gamsig.out$factors),
        identical(restored$sampled_commit_ids,cap$new.gamsig.out$sampled_commit_ids))
      record("factor.actual_save_reload_identity","pass","Serialized complete factors and sampled commit identities agree with the actual saved scope")
    }
  }
},error=function(err){if(is.function(checkpoint_callback))writeLines(
  vapply(sys.calls(),function(x)paste(deparse(x),collapse=" "),""),file.path(out,"restart_failure_stack.txt"))},
warning=function(w){warnings_seen <<- c(warnings_seen,conditionMessage(w));invokeRestart("muffleWarning")}),
error=function(err){record(paste0("route.",phase),"inconclusive",conditionMessage(err));writeLines(c(conditionMessage(err),capture.output(sys.calls())),file.path(out,"failure.txt"))})
