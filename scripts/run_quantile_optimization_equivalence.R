#!/usr/bin/env Rscript
# Bounded Q1 pair checks. Source definitions for tests without running main.
# Exact pair-check support. No algorithm is replaced or benchmark executed here.
qop_parse <- function(args) {
  allowed <- c("baseline-root","candidate-root","output-dir","phase","baseline-summary")
  if (!length(args) || length(args) %% 2L) stop("Use --key value pairs.")
  out <- list(phase="correctness"); seen <- character()
  for(i in seq.int(1L,length(args),by=2L)) {
    key <- sub("^--","",args[i])
    if(!startsWith(args[i],"--") || !key %in% allowed || key %in% seen) stop("Unknown/duplicate option: ",args[i])
    if(!nzchar(args[i+1L])) stop("Empty option: ",args[i])
    out[[key]] <- args[i+1L]; seen <- c(seen,key)
  }
  if(any(vapply(c("baseline-root","candidate-root","output-dir"),function(k) is.null(out[[k]]),logical(1))) ||
      !out$phase %in% c("correctness","timing","all")) stop("Supply both explicit roots, new output directory and a valid phase.")
  out
}

qop_finite_json <- function(x) {
  if(is.data.frame(x)) return(lapply(x,qop_finite_json))
  if(is.list(x)) return(lapply(x,qop_finite_json))
  if(is.numeric(x)) { x[!is.finite(x)] <- NA; return(x) }
  if(is.null(x) || is.logical(x) || is.character(x)) return(x)
  stop("Unsupported evidence value type: ",typeof(x))
}

qop_grid_schema <- function(grid) {
  list(names=names(grid),types=vapply(grid,typeof,character(1)),
    classes=lapply(grid,class),class=class(grid),row_names=attr(grid,"row.names"),
    attributes=attributes(grid))
}

qop_grid_contract <- function(grid) {
  expected <- c("gamma","branch","panel","quadrature_weight","log_quadrature_weight",
    "log_target","log_mass","nu","chi","psi","A","B","D","cross","log_c",
    "log_prior_gamma","E_sigma","E_inv_sigma","E_sigma2","E_log_sigma",
    "H_sigma_given_gamma","gig_backend","H_sigma_given_gamma_algebra",
    "conditional_entropy_identity_error","conditional_entropy_identity_relative_error",
    "gig_fallback","gig_error","bessel_logmass","logmass_crosscheck_error",
    "active_logmass_crosscheck_error","gig_fallback_reason","log_weight","normalized_weight","weight")
  types <- stats::setNames(rep("double",length(expected)),expected)
  types[c("branch","gig_backend","gig_fallback_reason")] <- "character"
  types["panel"] <- "integer"; types["gig_fallback"] <- "logical"
  is.data.frame(grid) && identical(names(grid),expected) &&
    identical(vapply(grid,typeof,character(1)),types) &&
    all(vapply(grid,function(x) is.null(attributes(x)),logical(1)))
}

qop_outcome <- function(fun,seed) {
  set.seed(seed); before <- qoc_rng(); warnings <- character()
  result <- tryCatch(withCallingHandlers(list(ok=TRUE,value=fun()),warning=function(w) {
    warnings <<- c(warnings,conditionMessage(w)); invokeRestart("muffleWarning")
  }),error=function(e) list(ok=FALSE,error_class=class(e),error=conditionMessage(e)))
  list(result=result,RNG_before=before,RNG_after=qoc_rng(),warnings=warnings)
}

qop_compare <- function(a,b) {
  list(exact_result=identical(a$result,b$result),RNG_before=identical(a$RNG_before,b$RNG_before),
    RNG_after=identical(a$RNG_after,b$RNG_after),warnings=identical(a$warnings,b$warnings))
}

qop_df_counter <- function(e) {
  counter <- new.env(parent=emptyenv()); counter$n <- 0L
  e$data.frame <- function(...) { counter$n <- counter$n+1L; base::data.frame(...) }
  list(reset=function() {counter$n <- 0L;invisible(NULL)},value=function() counter$n)
}

qop_pair_time <- function(a,b,seed,repetitions=5L) {
  if(repetitions!=5L) stop("Exactly five paired warm repetitions are required.")
  set.seed(seed); warm_a <- a(); set.seed(seed); warm_b <- b()
  rows <- vector("list",repetitions); exact <- identical(warm_a,warm_b)
  run <- function(fun) {
    set.seed(seed); rng_before <- qoc_rng(); start <- proc.time(); value <- fun(); finish <- proc.time()
    list(value=value,elapsed=unname((finish-start)[["elapsed"]]),
      user=unname((finish-start)[["user.self"]]),system=unname((finish-start)[["sys.self"]]),
      before=rng_before,after=qoc_rng())
  }
  for(i in seq_len(repetitions)) {
    order <- if(i %% 2L) c("baseline","candidate") else c("candidate","baseline")
    pair <- list()
    for(version in order) pair[[version]] <- run(if(version=="baseline") a else b)
    aa <- pair$baseline; bb <- pair$candidate
    identity <- identical(aa$value,warm_a) && identical(bb$value,warm_b) && identical(aa$value,bb$value) &&
      identical(aa$before,bb$before) && identical(aa$after,bb$after)
    exact <- exact && identity
    rows[[i]] <- list(repetition=i,order=order,baseline_elapsed=aa$elapsed,candidate_elapsed=bb$elapsed,
      baseline_user=aa$user,candidate_user=bb$user,baseline_system=aa$system,candidate_system=bb$system,
      speed_ratio=if(bb$elapsed>0) aa$elapsed/bb$elapsed else NA_real_,exact_result_and_RNG=identity)
  }
  av <- vapply(rows,`[[`,numeric(1),"baseline_elapsed"); bv <- vapply(rows,`[[`,numeric(1),"candidate_elapsed")
  ratios <- vapply(rows,`[[`,numeric(1),"speed_ratio")
  finite_ratios <- ratios[is.finite(ratios)]
  list(exact=exact,repetitions=rows,baseline_median=stats::median(av),candidate_median=stats::median(bv),
    median_pair_speed_ratio=if(length(finite_ratios)) stats::median(finite_ratios) else NA_real_,
    baseline_range=range(av),candidate_range=range(bv),timer_resolution_warning=any(c(av,bv)<=.001))
}

qop_main <- function(args,script) {
  if(length(script)!=1L) stop("Invoke through Rscript with an explicit script path.")
  harness <- normalizePath(file.path(dirname(script),".."),mustWork=TRUE)
  source(file.path(harness,"R/model_audit/quantile_optimization_components.R"))
  cfg <- qop_parse(args)
  for(pkg in c("jsonlite","digest")) if(!requireNamespace(pkg,quietly=TRUE)) stop("Missing package: ",pkg)
  baseline <- normalizePath(cfg[["baseline-root"]],mustWork=TRUE)
  candidate <- normalizePath(cfg[["candidate-root"]],mustWork=TRUE)
  if(identical(baseline,candidate)) stop("Roots must be distinct normalized source trees.")
  raw_out <- path.expand(cfg[["output-dir"]])
  out <- file.path(normalizePath(dirname(raw_out),mustWork=TRUE),basename(raw_out))
  if(file.exists(out) || dir.exists(out) || any(vapply(c(baseline,candidate,harness),function(r)
    identical(out,r)||startsWith(out,paste0(r,"/")),logical(1)))) stop("Output must be a new directory outside all source roots.")
  paths <- c(qoc_sources,"scripts/run_quantile_factor_engine_checks.R")
  hashes <- function(root) setNames(lapply(paths,function(p) digest::digest(file=file.path(root,p),algo="sha256")),paths)
  initial_a <- hashes(baseline); initial_b <- hashes(candidate)
  unchanged <- setdiff(paths,"R/model_audit/quantile_structured_candidate.R")
  if(!identical(initial_a[unchanged],initial_b[unchanged])) stop("Q1 comparison requires unchanged stable helper, engine and fixture definition.")
  if(!is.null(cfg[["baseline-summary"]])) {
    release <- jsonlite::read_json(cfg[["baseline-summary"]],simplifyVector=FALSE)
    if(!isTRUE(release$w1_complete)||!identical(release$source_sha256,initial_a)) stop("Baseline does not match the passing W1 receipt.")
  }
  dir.create(out,recursive=TRUE)
  a <- qoc_environment(baseline); b <- qoc_environment(candidate)
  rows <- list(); required <- character(); warnings_seen <- character(); frozen <- list()
  record <- function(id,status,scope,metrics=NULL,detail=NULL) {
    if(!status %in% c("pass","fail","inconclusive","not_run","measured")) stop("Unknown status.")
    row <- qop_finite_json(list(id=id,status=status,scope=scope,metrics=metrics,detail=detail))
    rows[[length(rows)+1L]] <<- row
    cat(jsonlite::toJSON(row,auto_unbox=TRUE,digits=17,na="null",null="null"),"\n",
      file=file.path(out,"quantile_optimization_equivalence_evidence.jsonl"),append=TRUE)
  }
  emit <- function(id,scope,fun) {
    required <<- c(required,id)
    tryCatch(withCallingHandlers({x <- fun();record(id,if(isTRUE(x$pass)) "pass" else "fail",scope,x$metrics,x$detail)},
      warning=function(w) {warnings_seen <<- c(warnings_seen,paste(id,conditionMessage(w)));invokeRestart("muffleWarning")}),
      error=function(e) record(id,"inconclusive",scope,detail=conditionMessage(e)))
  }
  record("manifest","pass","Distinct complete R dependency environments and exact source bytes",list(
    baseline_root=baseline,candidate_root=candidate,baseline_sha256=initial_a,candidate_sha256=initial_b,
    identical_algorithm_sources=identical(initial_a,initial_b),engine_a=a$qfe_version(),engine_b=b$qfe_version(),
    authority_a=a$qsc_authority(),authority_b=b$qsc_authority(),phase=cfg$phase,
    harness_sha256=digest::digest(file=script,algo="sha256"),
    component_support_sha256=digest::digest(file=file.path(harness,"R/model_audit/quantile_optimization_components.R"),algo="sha256"),
    threads=Sys.getenv(c("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")),R_version=R.version.string),
    "Only qsc source may differ. These source-owned base-parent environments contain all qsc/qsm/qfe dependencies and no native DLLs; they cannot resolve another version's functions. No full fit or production-size performance claim.")
  probabilities <- c(.05,.20,.35,.50,.65,.80,.95)

  if(cfg$phase %in% c("correctness","all")) {
    for(p in probabilities) for(family in c("al","exal")) local({
      p0 <- p; fam <- family; tag <- sprintf("p%02d",round(100*p0)); seed <- 68100L+round(100*p0)
      emit(paste("factor",tag,fam,sep="_"),"Exact complete factor/grid/schema and RNG equality",function() {
        fa <- qoc_fixture(baseline,a,p0,fam); fb <- qoc_fixture(candidate,b,p0,fam)
        oa <- qop_outcome(function() do.call(a$qfe_update,fa),seed)
        ob <- qop_outcome(function() do.call(b$qfe_update,fb),seed)
        flags <- qop_compare(oa,ob); flags$baseline_succeeded <- isTRUE(oa$result$ok); flags$candidate_succeeded <- isTRUE(ob$result$ok)
        if(fam=="exal" && isTRUE(oa$result$ok) && isTRUE(ob$result$ok)) {
          aa <- oa$result$value; bb <- ob$result$value
          ga <- aa$factor_metadata$payload$math$grid; gb <- bb$factor_metadata$payload$math$grid
          flags$grid_schema <- identical(qop_grid_schema(ga),qop_grid_schema(gb))
          flags$plain_grid_contract <- qop_grid_contract(ga) && qop_grid_contract(gb)
          frozen[[tag]] <<- list(a=aa,b=bb,fa=fa,fb=fb)
        }
        if(isTRUE(oa$result$ok) && isTRUE(ob$result$ok)) {
          ac <- a$qfe_commit_result(oa$result$value,iteration=1L)
          bc <- b$qfe_commit_result(ob$result$value,iteration=1L)
          flags$committed_result <- identical(ac,bc)
          da <- qop_outcome(function() a$qfe_draw(ac$factor_metadata,64L),seed+1000L)
          db <- qop_outcome(function() b$qfe_draw(bc$factor_metadata,64L),seed+1000L)
          flags$frozen_draw_and_RNG <- isTRUE(da$result$ok) && isTRUE(db$result$ok) &&
            all(unlist(qop_compare(da,db))) && !length(da$warnings) && !length(db$warnings)
          ea <- qop_outcome(function() a$qfe_draw(ac$factor_metadata,8L,seed=seed+2000L),seed+1001L)
          eb <- qop_outcome(function() b$qfe_draw(bc$factor_metadata,8L,seed=seed+2000L),seed+1001L)
          flags$explicit_seed_draw_and_RNG <- isTRUE(ea$result$ok) && isTRUE(eb$result$ok) &&
            all(unlist(qop_compare(ea,eb))) && identical(ea$RNG_before,ea$RNG_after) &&
            identical(eb$RNG_before,eb$RNG_after) && !length(ea$warnings) && !length(eb$warnings)
          flags$objective <- identical(a$qfe_objective(ac$factor_metadata),b$qfe_objective(bc$factor_metadata))
          saveRDS(list(baseline=oa$result$value,candidate=ob$result$value,
            committed_baseline=ac,committed_candidate=bc,baseline_draw=da,candidate_draw=db),
            file.path(out,paste0("factor_",tag,"_",fam,".rds")),version=2L)
        }
        list(pass=all(unlist(flags)) && !length(oa$warnings) && !length(ob$warnings),metrics=list(flags=flags,
          baseline_error=oa$result$error,candidate_error=ob$result$error),
          detail="Whole payload, grid column types/classes/attributes/row names, diagnostics, entropy, normalized priors, supports and factor IDs must be identical; an equal failure does not pass a valid case.")
      })
    })
    for(edge in c("named_stat","attributed_stat","named_scale_prior","attributed_p0")) local({
      kind <- edge
      emit(paste0("compatibility_",kind),"Accepted noncanonical scalar input retains legacy grid construction",function() {
        one <- frozen$p20; if(is.null(one)) stop("Missing p20 valid factor pair.")
        make_args <- function(e,f,stats) {
          p0 <- f$p0; aa <- f$prior_s[1]; bb <- f$prior_s[2]
          if(kind=="named_stat") stats$N <- stats::setNames(stats$N,"augmented_count")
          if(kind=="attributed_stat") attr(stats$sum_v,"audit_numeric_attribute") <- "accepted_original_input"
          if(kind=="named_scale_prior") {aa <- stats::setNames(aa,"prior_shape");bb <- stats::setNames(bb,"prior_scale")}
          if(kind=="attributed_p0") attr(p0,"audit_numeric_attribute") <- "accepted_original_input"
          prior <- e$qfe_gamma_prior(f$prior_g,f$prior_bounds)
          list(stats=stats,p0=p0,a_sigma=aa,b_sigma=bb,log_prior_gamma=prior$log_density,
            integration_support=f$bounds,prior_support=f$prior_bounds,orders=f$orders,tolerance=f$tolerance)
        }
        ca <- qop_df_counter(a); cb <- qop_df_counter(b)
        on.exit({rm("data.frame",envir=a);rm("data.frame",envir=b)},add=TRUE)
        aa <- make_args(a,one$fa,one$a$factor_metadata$payload$statistics)
        bb <- make_args(b,one$fb,one$b$factor_metadata$payload$statistics)
        oa <- qop_outcome(function() do.call(a$qsc_update,aa),68200L)
        ob <- qop_outcome(function() do.call(b$qsc_update,bb),68200L)
        flags <- qop_compare(oa,ob); flags$baseline_succeeded <- isTRUE(oa$result$ok); flags$candidate_succeeded <- isTRUE(ob$result$ok)
        flags$legacy_builder_call_count <- identical(ca$value(),cb$value())
        if(isTRUE(oa$result$ok)&&isTRUE(ob$result$ok)) flags$grid_schema <- identical(qop_grid_schema(oa$result$value$grid),qop_grid_schema(ob$result$value$grid))
        list(pass=all(unlist(flags)) && !length(oa$warnings) && !length(ob$warnings),
          metrics=list(flags=flags,baseline_data_frame_calls=ca$value(),candidate_data_frame_calls=cb$value(),
            baseline_error=oa$result$error,candidate_error=ob$result$error),
          detail="Counters are isolated R aliases; they observe explicit qsc data.frame construction only. The named/attributed accepted inputs must retain the original builder and exact public result, not be rejected or silently canonicalized.")
      })
    })
    emit("unresolved_refinement","Exact one-order unresolved factor and adapter refusal",function() {
      one <- frozen$p20; if(is.null(one)) stop("Missing p20 pair.")
      run <- function(e,f,stat) {
        prior <- e$qfe_gamma_prior(f$prior_g,f$prior_bounds)
        e$qsc_update(stat,f$p0,f$prior_s[1],f$prior_s[2],prior$log_density,
          integration_support=f$bounds,prior_support=f$prior_bounds,orders=12L,tolerance=f$tolerance)
      }
      oa <- qop_outcome(function() run(a,one$fa,one$a$factor_metadata$payload$statistics),68300L)
      ob <- qop_outcome(function() run(b,one$fb,one$b$factor_metadata$payload$statistics),68300L)
      flags <- qop_compare(oa,ob); flags$both_returned <- isTRUE(oa$result$ok)&&isTRUE(ob$result$ok)
      if(flags$both_returned) {
        flags$both_unresolved <- !oa$result$value$converged && !ob$result$value$converged
        ra <- qop_outcome(function() a$qsc_as_legacy(oa$result$value),68301L)
        rb <- qop_outcome(function() b$qsc_as_legacy(ob$result$value),68301L)
        flags$matching_refusal <- !ra$result$ok && !rb$result$ok && identical(ra$result,rb$result)
      }
      list(pass=all(unlist(flags)) && !length(oa$warnings) && !length(ob$warnings),metrics=list(flags=flags),detail="A matched unresolved factor is the expected result of a single refinement order; neither adapter may silently accept it.")
    })
    emit("invalid_Gram_refusal","Public invalid-statistic error and RNG preservation",function() {
      one <- frozen$p20; if(is.null(one)) stop("Missing p20 pair.")
      bad <- one$a$factor_metadata$payload$statistics; bad$sum_sr_inv <- 1e5
      run <- function(e,f) {
        prior <- e$qfe_gamma_prior(f$prior_g,f$prior_bounds)
        e$qsc_update(bad,f$p0,f$prior_s[1],f$prior_s[2],prior$log_density,integration_support=f$bounds,prior_support=f$prior_bounds)
      }
      oa <- qop_outcome(function() run(a,one$fa),68400L);ob <- qop_outcome(function() run(b,one$fb),68400L)
      flags <- qop_compare(oa,ob);flags$both_refused <- !oa$result$ok&&!ob$result$ok
      list(pass=all(unlist(flags)) && !length(oa$warnings) && !length(ob$warnings),metrics=list(flags=flags,baseline_error=oa$result$error),detail="A matching public validation refusal passes only this explicitly invalid fixture.")
    })
  }

  if(cfg$phase %in% c("timing","all")) for(p in c(.05,.50,.95)) local({
    p0 <- p;tag <- sprintf("p%02d",round(100*p0))
    emit(paste0("warm_pair_",tag),"Five alternating paired warm complete-factor timings",function() {
      fa <- qoc_fixture(baseline,a,p0);fb <- qoc_fixture(candidate,b,p0)
      timing <- qop_pair_time(function() do.call(a$qfe_update,fa),function() do.call(b$qfe_update,fb),68500L+round(p0*100))
      list(pass=timing$exact && !timing$timer_resolution_warning,metrics=timing,
        detail="Both source-owned environments warm once; five AB/BA pairs use identical scientific work and seed. Setup, serialization, equality comparisons and profiles are outside elapsed intervals. No production-size speed claim.")
    })
  })

  emit("source_preservation","Both selected source trees unchanged",function() list(pass=identical(initial_a,hashes(baseline))&&identical(initial_b,hashes(candidate))))
  tags <- sprintf("p%02d",round(100*probabilities))
  expected <- c("manifest",if(cfg$phase %in% c("correctness","all")) c(
    unlist(lapply(tags,function(tag) paste("factor",tag,c("al","exal"),sep="_"))),
    paste0("compatibility_",c("named_stat","attributed_stat","named_scale_prior","attributed_p0")),"unresolved_refinement","invalid_Gram_refusal"),
    if(cfg$phase %in% c("timing","all")) paste0("warm_pair_",c("p05","p50","p95")),"source_preservation")
  ids <- vapply(rows,`[[`,character(1),"id");statuses <- vapply(rows,`[[`,character(1),"status")
  complete <- !anyDuplicated(ids)&&setequal(ids,expected)&&all(statuses=="pass")&&!length(warnings_seen)
  summary <- qop_finite_json(list(schema_version=1L,configuration=cfg,expected_case_ids=expected,
    baseline_source_sha256=initial_a,candidate_source_sha256=initial_b,
    counts=as.list(table(factor(statuses,levels=c("pass","fail","inconclusive","not_run","measured")))),
    warnings=warnings_seen,rows=rows,complete=complete,
    scope="Exact component pair qualification; no actual driver fit or full-posterior/production-size performance claim"))
  jsonlite::write_json(summary,file.path(out,"quantile_optimization_equivalence_summary.json"),auto_unbox=TRUE,pretty=TRUE,digits=17,na="null",null="null")
  cat(jsonlite::toJSON(list(complete=complete,counts=summary$counts,output=out),auto_unbox=TRUE,na="null"),"\n")
  invisible(if(complete) 0L else 1L)
}

if (sys.nframe() == 0L) {
  argv <- commandArgs(FALSE)
  script <- sub("^--file=", "", argv[startsWith(argv,"--file=")])
  quit(status=qop_main(commandArgs(TRUE),script))
}
