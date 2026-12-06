#!/usr/bin/env Rscript
# Isolated selected-source witnesses. Never evaluate a production driver or fit.
args <- commandArgs(TRUE)
cfg <- list(repo_root=getwd())
i <- 1L
while(i<=length(args)) {
  if(!startsWith(args[i],"--")||i==length(args))stop("Expected --key value")
  cfg[[gsub("-","_",substring(args[i],3L),fixed=TRUE)]] <- args[i+1L]
  i <- i+2L
}
stopifnot(requireNamespace("jsonlite",quietly=TRUE),requireNamespace("digest",quietly=TRUE))
repo <- normalizePath(cfg$repo_root,mustWork=TRUE)
if(is.null(cfg$output_dir))stop("--output-dir is required")
out <- normalizePath(cfg$output_dir,mustWork=FALSE)
if(file.exists(out)||dir.exists(out))stop("Output must be new")
if(identical(out,repo)||startsWith(out,paste0(repo,"/")))stop("Output must be external")
dir.create(out,recursive=TRUE)
sha <- function(p)digest::digest(file=p,algo="sha256")
txt <- function(x)paste(deparse(x,width.cutoff=500),collapse="\n")
lhs <- function(x)if(is.call(x)&&length(x)==3L&&is.symbol(x[[1]])&&
  as.character(x[[1]])%in%c("<-","=")&&is.symbol(x[[2]]))as.character(x[[2]])else""
one <- function(v,label) {
  if(length(v)!=1L)stop(label,": expected one source expression, found ",length(v))
  v[[1L]]
}
rows <- list();sources <- list()
record <- function(id,status,scope,metric=NULL,detail=NULL) {
  rows[[length(rows)+1L]] <<- list(id=id,status=status,scope=scope,metric=metric,detail=detail)
  jsonlite::write_json(list(rows=rows,sources=sources),file.path(out,"guard_paths_summary.json"),
    auto_unbox=TRUE,pretty=TRUE,null="null",na="null",digits=16)
}
source_parts <- function(route) {
  file <- file.path(repo,if(route=="drop")"DISC_Optimal_Synth_Ranges_W.r"else"DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
  parsed <- as.list(parse(file,keep.source=FALSE))
  owner <- one(Filter(function(x)lhs(x)=="objective_deltas"&&is.call(x[[3]])&&
    identical(x[[3]][[1]],as.name("function")),parsed),"objective_deltas lexical owner")
  body <- as.list(owner[[3]][[3]])[-1L]
  main <- one(Filter(function(x)is.call(x)&&identical(x[[1]],as.name("while"))&&
    grepl("FLAG",txt(x[[2]]),fixed=TRUE),body),"main while owner")
  loop <- as.list(main[[3]])[-1L]
  gfirst <- which(vapply(loop,function(x)lhs(x)=="guard_decision",FALSE))
  glast <- which(vapply(loop,function(x)is.call(x)&&identical(x[[1]],as.name("if"))&&
    identical(x[[2]],quote(!is.null(state_guard_reason))),FALSE))
  if(length(gfirst)!=1L||length(glast)!=1L||gfirst>=glast)stop("Guard block selection ambiguous")
  guard <- as.call(c(list(as.name("{")),loop[seq.int(gfirst,glast)]))
  tfirst <- which(vapply(body,function(x)lhs(x)=="terminal_sampling_guard_is_active",FALSE))
  tlast <- which(vapply(body,function(x)is.call(x)&&identical(x[[1]],as.name("if"))&&
    grepl("terminal_sampling_guard_is_active",txt(x[[2]]),fixed=TRUE),FALSE))
  if(length(tfirst)!=1L||length(tlast)!=1L||tfirst>=tlast)stop("Terminal block selection ambiguous")
  terminal <- as.call(c(list(as.name("{")),body[seq.int(tfirst,tlast)]))
  manifest <- list(route=route,source=file,source_sha256=sha(file),lexical_owner="objective_deltas",
    guard_owner="direct statements in main while(FLAG), guard_decision through restoration conditional",
    guard_AST=txt(guard),terminal_owner="direct post-loop statements, terminal activation through actual stop conditional",
    terminal_AST=txt(terminal),allowed_substitutions=c("diagnostic emitter captures its arguments instead of writing external diagnostics",
      "flush.console is an inert I/O operation; no statistical expression, guard decision or stop is replaced"))
  jsonlite::write_json(manifest,file.path(out,paste0(route,"_selected_source.json")),auto_unbox=TRUE,pretty=TRUE)
  sources[[route]] <<- manifest[c("source","source_sha256","lexical_owner")]
  list(guard=guard,terminal=terminal)
}
helpers <- new.env(parent=baseenv())
helper_path <- file.path(repo,"R","disc_w","09_fit_guards.R")
sys.source(helper_path,envir=helpers)
sources$guard_helpers <- list(source=helper_path,source_sha256=sha(helper_path))
diagnostic_environment <- function() {
  e <- new.env(parent=helpers)
  e$.diagnostics <- list()
  e$disc_sampling_diag_emit <- function(...) {
    e$.diagnostics[[length(e$.diagnostics)+1L]] <- list(...)
    invisible(NULL)
  }
  e$flush.console <- function()invisible(NULL)
  e
}
rollback_fixture <- function(case) {
  e <- diagnostic_environment()
  oldtheta <- list(sm=matrix(c(.1,.2,.3,.4),2),sC=array(diag(c(.2,.3)),c(2,2,1)),tag="accepted state")
  compatible <- list(E.gam=matrix(c(.02,.04,.06)),E.sigma=matrix(c(.3,.5,.7)),tag="state-compatible scale tuple")
  candidates <- list(theta=list(sm=oldtheta$sm*20,tag="rejected candidate state"),
    sts=list(E.sts=matrix(c(.9,.8,.7)),tag="candidate historical half-normal"),
    uts=list(E.uts=matrix(c(8,9,10)),tag="candidate historical mixture"),
    stsf=list(E.sts=list(matrix(.9)),tag="candidate forecast half-normal"),
    utsf=list(E.uts=list(matrix(9)),tag="candidate forecast mixture"),
    gs=list(E.gam=matrix(c(.2,.3,.4)),E.sigma=matrix(c(3,4,5)),tag="candidate scale tuple"),
    W=list(array(diag(c(7,8)),c(2,2,1))))
  old <- list(theta=oldtheta,sts=list(E.sts=matrix(c(.1,.2,.3)),tag="accepted historical half-normal"),
    uts=list(E.uts=matrix(c(1,2,3)),tag="accepted historical mixture"),
    stsf=list(E.sts=list(matrix(.2)),tag="accepted forecast half-normal"),
    utsf=list(E.uts=list(matrix(2)),tag="accepted forecast mixture"),
    W=list(array(diag(c(.1,.2)),c(2,2,1))))
  values <- list(cur.theta.out=old$theta,cur.sts.out=old$sts,cur.uts.out=old$uts,
    cur.sts.out_f=old$stsf,cur.uts.out_f=old$utsf,cur.covs_list=old$W,
    cur.gamsig.out=list(tag="not the state-compatible scale tuple"),
    new.theta.out=candidates$theta,new.sts.out=candidates$sts,new.uts.out=candidates$uts,
    new.sts.out_f=candidates$stsf,new.uts.out_f=candidates$utsf,new.gamsig.out=candidates$gs,new.covs_list=candidates$W,
    state_compatible.gamsig.out=compatible,state_compatible_gamsig_update_iters=7L,state_compatible_iter=9L,
    elbo=-99,ELBO=-99,seq.elbo=matrix(c(-102,-101,-99),1),prev_ELBO_iter=-101,
    old.gam=c(.01,.03,.05),old.sig=c(.2,.4,.6),new.gam=c(.2,.3,.4),new.sig=c(3,4,5),
    seq.gamma=matrix(seq(.1,.9,length.out=9),3),seq.sigma=matrix(seq(1,9),3),
    gamma_delta_vec=rep(5,3),sigma_delta_vec=rep(6,3),crit_ELBO=.5,crit_sigma_exp=.5,crit_gamma_exp=.5,
    crit_state_norm_sq=.5,conv.check=.5,state_norm_sq=sum(candidates$theta$sm^2),prev_state_norm_sq=sum(oldtheta$sm^2),
    sigma_exp=4,gamma_exp=.3,theta_update=TRUE,gamsig_frozen_now=FALSE,state_guard_enabled=TRUE,
    iter=12L,DISC_GAMSIG_STATE_GUARD_START_ITER=0L,state_norm_abs_cap=1e12,state_norm_max_ratio=25,
    TT_sub=2L,DISC_GAMSIG_STATE_NORM_ABS_CAP_SCALE="per_time",state_norm_ratio_ref_floor=NA_real_,
    state_guard_count=2L,last_state_guard_iter=8L,last_state_guard_reason="previous guard",DISC_W_AL_MODE=FALSE,
    DISC_GAMSIG_MEDIAN_STATE_GUARD_SIGMA_ONLY_ENABLED=FALSE,DISC_GAMSIG_MEDIAN_SIGMA_ONLY_FALLBACK_TOL=1e-8,
    p0=.35,gamsig_dynamic_freeze_until_iter=5L,state_hold_until_iter=5L,gamsig_state_guard_step_scale=1,
    DISC_GAMSIG_STATE_GUARD_STEP_BACKOFF_FACTOR=.2,DISC_GAMSIG_STATE_GUARD_MIN_STEP_SCALE=.005,
    DISC_GAMSIG_STATE_GUARD_STEP_BACKOFF_ENABLED=TRUE,state_guard_refreeze_iters=10L,state_hold_after_guard_iters=10L,
    DISC_GAMSIG_STATE_GUARD_MIN_REFREEZE_ITERS=1L,DISC_GAMSIG_STATE_GUARD_MIN_HOLD_ITERS=1L,
    DISC_GAMSIG_STATE_GUARD_HOLD_STEP_SCALE_ENABLED=TRUE,gamsig_update_iters=11L,
    DISC_GAMSIG_OBJECTIVE_GUARD_LOG_FAILURES=FALSE)
  if(case=="finite_guard")values$elbo <- Inf
  if(case=="missing_previous_objective") {values$elbo <- Inf;values$prev_ELBO_iter <- NA_real_}
  if(case=="healthy_admitted") {values$state_norm_sq <- values$prev_state_norm_sq;values$new.theta.out <- oldtheta}
  if(case=="AL_median_growth_guard") {values$DISC_W_AL_MODE <- TRUE;values$p0 <- .5;values$DISC_GAMSIG_MEDIAN_STATE_GUARD_SIGMA_ONLY_ENABLED <- TRUE}
  list2env(values,e)
  list(environment=e,old=old,compatible=compatible,case=case,before=values)
}
run_rollback <- function(route,expr) {
  for(case in c("growth_guard","finite_guard","missing_previous_objective","AL_median_growth_guard","healthy_admitted")) {
    f <- rollback_fixture(case);e <- f$environment
    failure <- tryCatch({eval(expr,e);NULL},error=function(err)conditionMessage(err))
    expected_guard <- case!="healthy_admitted"
    checks <- list(no_unexpected_error=is.null(failure))
    sequence_info <- NULL
    if(is.null(failure)&&expected_guard) {
      expected <- list(new.theta.out=f$old$theta,new.sts.out=f$old$sts,new.uts.out=f$old$uts,
        new.sts.out_f=f$old$stsf,new.uts.out_f=f$old$utsf,new.gamsig.out=f$compatible,new.covs_list=f$old$W)
      for(n in names(expected))checks[[paste0("restored_",n)]] <- identical(get(n,e),expected[[n]])
      previous_objective <- if(case=="missing_previous_objective")0 else -101
      checks$restored_objective <- identical(as.numeric(e$elbo),previous_objective)&&identical(as.numeric(e$ELBO),previous_objective)&&
        identical(as.numeric(e$seq.elbo[1,ncol(e$seq.elbo)]),previous_objective)
      # Assigning a double last column can coerce an integer matrix as a whole.
      # Earlier columns must retain exact numeric values, dimensions and labels;
      # integer/double storage equivalence is recorded rather than called drift.
      sequence_info <- setNames(lapply(c("seq.elbo","seq.gamma","seq.sigma"),function(n) {
        actual <- get(n,e)[,1:2,drop=FALSE]
        previous <- f$before[[n]][,1:2,drop=FALSE]
        list(shape_identical=identical(dim(actual),dim(previous)),
          dimnames_identical=identical(dimnames(actual),dimnames(previous)),
          exact_numeric_values_identical=is.numeric(actual)&&is.numeric(previous)&&
            identical(as.numeric(actual),as.numeric(previous)),
          previous_storage_type=typeof(previous),returned_storage_type=typeof(actual),
          maximum_absolute_value_change=max(abs(actual-previous)))
      }),c("seq.elbo","seq.gamma","seq.sigma"))
      checks$prior_sequence_columns_preserved <- all(vapply(sequence_info,function(z)
        isTRUE(z$shape_identical)&&isTRUE(z$dimnames_identical)&&isTRUE(z$exact_numeric_values_identical),FALSE))
      checks$last_scale_history_restored <- identical(as.numeric(e$seq.gamma[,ncol(e$seq.gamma)]),as.numeric(f$compatible$E.gam))&&
        identical(as.numeric(e$seq.sigma[,ncol(e$seq.sigma)]),as.numeric(f$compatible$E.sigma))
      checks$scale_update_count_restored <- identical(e$gamsig_update_iters,7L)
      checks$all_convergence_statistics_invalidated <- all(is.infinite(c(e$crit_ELBO,e$crit_sigma_exp,e$crit_gamma_exp,e$crit_state_norm_sq,e$conv.check)))
      checks$zero_scale_deltas <- identical(e$gamma_delta_vec,rep(0,3))&&identical(e$sigma_delta_vec,rep(0,3))
      checks$restored_state_norm <- identical(e$state_norm_sq,sum(f$old$theta$sm^2))
      checks$restored_scale_summaries <- identical(e$new.gam,as.numeric(f$compatible$E.gam))&&
        identical(e$new.sig,as.numeric(f$compatible$E.sigma))&&identical(e$gamma_exp,mean(f$compatible$E.gam))&&
        identical(e$sigma_exp,mean(f$compatible$E.sigma))
      checks$guard_counter_and_iteration <- identical(e$state_guard_count,3L)&&identical(e$last_state_guard_iter,12L)
      checks$backoff_and_windows <- identical(e$gamsig_state_guard_step_scale,.2)&&
        identical(e$gamsig_dynamic_freeze_until_iter,14L)&&identical(e$state_hold_until_iter,14L)&&isTRUE(e$gamsig_frozen_now)
      checks$actual_guard_reason_present <- !is.null(e$guard_decision$reason)
      checks$finite_guard_classification <- identical(isTRUE(e$guard_decision$finite_guard),case%in%c("finite_guard","missing_previous_objective"))
    } else if(is.null(failure)) {
      checks$no_guard_reason <- is.null(e$guard_decision$reason)
      checks$no_guard_counter_change <- identical(e$state_guard_count,2L)
      checks$accepted_scale_tuple_committed <- identical(e$state_compatible.gamsig.out,f$before$new.gamsig.out)&&
        identical(e$state_compatible_gamsig_update_iters,11L)&&identical(e$state_compatible_iter,12L)
      checks$accepted_factors_preserved <- identical(e$new.sts.out,f$before$new.sts.out)&&identical(e$new.covs_list,f$before$new.covs_list)
    }
    saveRDS(list(before=f$before,after=as.list(e),checks=checks),file.path(out,paste0(route,"_",case,".rds")))
    record(paste("guard",route,case,sep="."),if(all(unlist(checks)))"pass"else"fail",
      "Actual selected main-loop guard decision and rollback/admission statements; synthetic distinguishable tuples",
      list(checks=checks,error=failure,prior_sequence_comparisons=sequence_info),"No fitting, numerical pathology search, or full-driver convergence claim. Median exAL zero-anchor recovery is separately unassessed.")
  }
}
run_terminal <- function(route,expr) {
  cases <- list(
    off_recent_frozen=list(mode="off",median=TRUE,count=2L,last=49L,freeze=52L,require_frozen=TRUE,reject=FALSE,active=FALSE,blocked=TRUE),
    on_no_guard=list(mode="fail_fast",median=TRUE,count=0L,last=NA_integer_,freeze=0L,require_frozen=TRUE,reject=FALSE,active=TRUE,blocked=FALSE),
    on_old_guard_admitted=list(mode="fail_fast",median=TRUE,count=2L,last=10L,freeze=0L,require_frozen=TRUE,reject=FALSE,active=TRUE,blocked=FALSE),
    on_recent_frozen_rejected=list(mode="fail_fast",median=TRUE,count=2L,last=49L,freeze=52L,require_frozen=TRUE,reject=TRUE,active=TRUE,blocked=TRUE),
    on_recent_unfrozen_rejected=list(mode="fail_fast",median=TRUE,count=2L,last=49L,freeze=0L,require_frozen=TRUE,reject=TRUE,active=TRUE,blocked=TRUE),
    on_old_frozen_rejected=list(mode="fail_fast",median=TRUE,count=2L,last=10L,freeze=52L,require_frozen=TRUE,reject=TRUE,active=TRUE,blocked=TRUE),
    recent_only_old_frozen_admitted=list(mode="fail_fast",median=TRUE,count=2L,last=10L,freeze=52L,require_frozen=FALSE,reject=FALSE,active=TRUE,blocked=FALSE),
    nonmedian_recent_frozen_admitted=list(mode="fail_fast",median=FALSE,count=2L,last=49L,freeze=52L,require_frozen=TRUE,reject=FALSE,active=FALSE,blocked=TRUE))
  for(case in names(cases)) {
    c <- cases[[case]];e <- diagnostic_environment()
    values <- list(DISC_GAMSIG_TERMINAL_SAMPLING_GUARD_MODE=c$mode,median_quantile_active=c$median,
      DISC_GAMSIG_TERMINAL_SAMPLING_GUARD_MAX_GUARD_LAG_ITERS=5L,DISC_GAMSIG_TERMINAL_SAMPLING_GUARD_REQUIRE_FROZEN=c$require_frozen,
      DISC_GAMSIG_TERMINAL_SAMPLING_GUARD_MIN_GUARD_COUNT=1L,state_guard_count=c$count,last_state_guard_iter=c$last,
      iter=50L,gamsig_dynamic_freeze_until_iter=c$freeze,state_hold_until_iter=0L,gamsig_frozen_now=FALSE,
      gamsig_update_iters=40L,DISC_GAMSIG_MIN_UPDATE_ITERS=30L,last_state_guard_reason="fixture_guard",
      near_zero_fallback_count=0L,last_near_zero_fallback_iter=NA_integer_,p0=if(c$median).5 else .35)
    list2env(values,e)
    error <- tryCatch({eval(expr,e);NULL},error=function(err)conditionMessage(err))
    stopped_as_guard <- !is.null(error)&&startsWith(error,"terminal sampling guard tripped for p0=")
    checks <- list(expected_stop=identical(stopped_as_guard,c$reject),no_unexpected_error=is.null(error)||stopped_as_guard,
      actual_activation=identical(isTRUE(e$terminal_sampling_guard_is_active),c$active),
      actual_blocking_state=identical(isTRUE(e$terminal_sampling_guard_blocked),c$blocked),
      diagnostic_emitted=length(e$.diagnostics)==1L)
    record(paste("terminal",route,case,sep="."),if(all(unlist(checks)))"pass"else"fail",
      "Actual selected post-loop terminal admission/rejection statements; expected stop is checked by its exact message prefix",
      list(checks=checks,error=error,input=values),"Tail fail_fast exports do not activate the median-only terminal gate; no native sampling or fit is executed.")
  }
}
for(route in c("drop","keep"))tryCatch({
  parts <- source_parts(route)
  run_rollback(route,parts$guard)
  run_terminal(route,parts$terminal)
},error=function(err)record(paste0("guard_paths.",route,".execution"),"inconclusive","Source-selection or fixture execution could not complete",detail=conditionMessage(err)))
jsonlite::write_json(list(rows=rows,sources=sources,configuration=cfg,
  status_counts=as.list(table(vapply(rows,`[[`,"","status")))),file.path(out,"guard_paths_summary.json"),
  auto_unbox=TRUE,pretty=TRUE,null="null",na="null",digits=16)
cat(jsonlite::toJSON(as.list(table(vapply(rows,`[[`,"","status"))),auto_unbox=TRUE),"\n")
if(any(vapply(rows,function(x)x$status!="pass",FALSE)))quit(status=1L)
