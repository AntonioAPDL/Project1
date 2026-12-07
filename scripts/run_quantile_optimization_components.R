#!/usr/bin/env Rscript
# W1/W2 frozen quantile components only. No driver, fit, native build or fetch.
argv <- commandArgs(FALSE); script <- sub("^--file=", "", argv[startsWith(argv,"--file=")])
if (length(script)!=1L) stop("Run this harness with Rscript.")
harness_root <- normalizePath(file.path(dirname(script),".."),mustWork=TRUE)
source(file.path(harness_root,"R/model_audit/quantile_optimization_components.R"))
cfg <- qoc_parse(commandArgs(TRUE))
for (pkg in c("jsonlite","digest")) if (!requireNamespace(pkg,quietly=TRUE)) stop("Missing package: ",pkg)
root <- normalizePath(cfg[["source-root"]],mustWork=TRUE)
out <- normalizePath(cfg[["output-dir"]],mustWork=FALSE)
if (file.exists(out) || dir.exists(out) || identical(out,root) || startsWith(out,paste0(root,"/")) ||
    identical(out,harness_root) || startsWith(out,paste0(harness_root,"/"))) stop("Output must be a new external directory.")
paths <- c(qoc_sources,"scripts/run_quantile_factor_engine_checks.R")
hashes <- function() setNames(lapply(paths,function(p) digest::digest(file=file.path(root,p),algo="sha256")),paths)
before_hashes <- hashes()
if (cfg$phase=="w2") {
  release <- jsonlite::read_json(cfg[["baseline-summary"]],simplifyVector=FALSE)
  if (!isTRUE(release$w1_complete) || !identical(release$source_sha256,before_hashes)) stop("W2 needs a passing exact-source W1 release.")
}
dir.create(out,recursive=TRUE)
plain <- qoc_environment(root); measured <- qoc_environment(root); instrumentation <- qoc_instrument(measured)
probabilities <- c(.05,.20,.35,.50,.65,.80,.95)
rows <- list(); warnings_seen <- character(); required <- character(); witnesses <- list()
record <- function(id,status,scope,metrics=NULL,detail=NULL) {
  row <- list(id=id,status=status,scope=scope,metrics=metrics,detail=detail)
  rows[[length(rows)+1L]] <<- row
  cat(jsonlite::toJSON(row,auto_unbox=TRUE,digits=17,null="null",na="null"),"\n",
    file=file.path(out,"quantile_optimization_components_evidence.jsonl"),append=TRUE)
}
emit <- function(id,scope,fun) {
  required <<- c(required,id)
  tryCatch(withCallingHandlers({
    x <- fun(); record(id,if(isTRUE(x$pass)) "pass" else "fail",scope,x$metrics,x$detail)
  },warning=function(w) { warnings_seen <<- c(warnings_seen,paste(id,conditionMessage(w))); invokeRestart("muffleWarning") }),
    error=function(e) record(id,"inconclusive",scope,detail=conditionMessage(e)))
}
record("manifest","pass","Frozen source/method/component identity",list(
  source_root=root,source_sha256=before_hashes,harness_sha256=digest::digest(file=script,algo="sha256"),
  support_sha256=digest::digest(file=file.path(harness_root,"R/model_audit/quantile_optimization_components.R"),algo="sha256"),
  phase=cfg$phase,R_version=R.version.string,packages=lapply(c("jsonlite","digest"),function(p) as.character(utils::packageVersion(p))),
  threads=Sys.getenv(c("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")),
  engine=plain$qfe_version(),authority=plain$qsc_authority()),
  "No fits, native builds, input fetching, production choices or algorithm mutation. Instrumented counts are inclusive call counts, not additive timing sections.")

for (p in probabilities) local({
  p0 <- p; tag <- sprintf("p%02d",round(100*p0))
  f <- qoc_fixture(root,plain,p0); seed <- 616000L+round(p0*100)
  if (cfg$phase %in% c("w1","all")) {
    for (family in c("al","exal")) local({
      fam <- family; id <- paste("neutrality",tag,fam,sep="_")
      emit(id,"Uninstrumented versus counted complete original-v factor and RNG identity",function() {
        a <- qoc_fixture(root,plain,p0,fam); b <- qoc_fixture(root,measured,p0,fam)
        instrumentation$reset(); set.seed(seed); initial <- qoc_rng()
        x <- do.call(plain$qfe_update,a); after_plain <- qoc_rng()
        set.seed(seed); y <- do.call(measured$qfe_update,b); after_measured <- qoc_rng()
        flags <- c(exact_factor=identical(x,y),RNG_equal=identical(after_plain,after_measured),
          deterministic_no_RNG=identical(initial,after_plain),expected_count=x$factor_metadata$payload$statistics$N==12,
          converged=isTRUE(x$factor_metadata$payload$converged))
        if(fam=="exal") witnesses[[tag]] <<- x
        list(pass=all(flags),metrics=list(flags=as.list(flags),counts=instrumentation$counts(),
          augmented_count=x$factor_metadata$payload$statistics$N,factor_id=x$factor_id,
          factorization=x$factorization),detail="Counts instrument only an isolated dependency environment. Whole mathematical payloads must be exactly identical.")
      })
    })
    emit(paste0("independent_kernel_",tag),"Direct expected Gaussian/exponential/prior row kernel",function() {
      x <- witnesses[[tag]]; if(is.null(x)) stop("Missing neutral frozen exAL witness.")
      stat <- x$factor_metadata$payload$statistics
      prior <- plain$qfe_gamma_prior(f$prior_g,f$prior_bounds)
      grid <- expand.grid(sigma=c(.3,1.2),gamma=c(.2*f$bounds[1],0,.2*f$bounds[2]))
      delta <- errors <- numeric(nrow(grid))
      for(j in seq_len(nrow(grid))) {
        direct <- qoc_direct_kernel(f,grid$sigma[j],grid$gamma[j])
        actual <- plain$qsc_joint_log_kernel(grid$sigma[j],grid$gamma[j],stat,p0,
          f$prior_s[1],f$prior_s[2],prior$log_density,f$bounds)
        delta[j] <- abs(actual-direct$value)/max(1,abs(actual),abs(direct$value)); errors[j] <- direct$prior_normalization_error
      }
      list(pass=max(delta)<1e-10 && max(errors)<1e-9,metrics=list(max_scaled_kernel_error=max(delta),
        prior_reference_error=max(errors),points=grid),detail="Observation rows and each member remain explicit; no candidate sufficient-statistic algebra in the reference.")
    })
  }
  if (cfg$phase %in% c("w2","all")) {
    result <- witnesses[[tag]]
    if(is.null(result)) result <- do.call(plain$qfe_update,f)
    factor <- plain$qfe_commit_result(result,iteration=1L)$factor_metadata
    stats <- factor$payload$statistics; prior <- plain$qfe_gamma_prior(f$prior_g,f$prior_bounds)
    gamma <- seq(.8*f$bounds[1],.8*f$bounds[2],length.out=31L)
    components <- list(
      terms_validation=function() lapply(gamma,function(g) plain$qsc_terms(g,stats,p0,f$prior_s[1],f$prior_s[2],prior$log_density)),
      prior_support_rules=function() list(support=plain$qsc_native_support(p0),prior=plain$qfe_gamma_prior(f$prior_g,f$prior_bounds)$specification,
        rules=lapply(c(12L,24L,48L,96L),plain$qsc_legendre)),
      quadrature_complete=function() do.call(plain$qfe_update,f),
      factor_hash=function() plain$qfe_hash(factor),
      frozen_draw64=function() plain$qfe_draw(factor,64L))
    batches <- c(terms_validation=8L,prior_support_rules=8L,quadrature_complete=1L,factor_hash=16L,frozen_draw64=1L)
    for(name in names(components)) local({
      label <- name; fun <- components[[name]]
      emit(paste("timing",tag,label,sep="_"),"Five warm uninstrumented component repetitions",function() {
        timing <- qoc_repeat(fun,batch=batches[[label]],seed=if(label=="frozen_draw64") seed else NULL)
        list(pass=timing$all_repeats_identical,metrics=timing,
          detail="Elapsed/user/system time includes only the named component batch; no forced GC inside timing; call counts are measured separately. A timer-resolution warning is not a speed claim.")
      })
    })
    emit(paste0("counts_profile_",tag),"Separate counted/line-profiled selected-source update neutrality",function() {
      mf <- qoc_fixture(root,measured,p0); instrumentation$reset()
      profile <- file.path(out,paste0("Rprof_",tag,".out")); set.seed(seed); before <- qoc_rng()
      utils::Rprof(profile,interval=.01,line.profiling=TRUE)
      value <- tryCatch(do.call(measured$qfe_update,mf),finally=utils::Rprof(NULL))
      after <- qoc_rng(); exact <- identical(value,result)
      prof <- tryCatch(utils::summaryRprof(profile,lines="show"),error=function(e) list(unresolved=conditionMessage(e)))
      saveRDS(prof,file.path(out,paste0("Rprof_",tag,"_summary.rds")))
      list(pass=exact && identical(before,after) && is.null(prof$unresolved),metrics=list(exact_factor=exact,RNG_unchanged=identical(before,after),
        counts=instrumentation$counts(),profile_file=basename(profile),grid_nodes=nrow(factor$payload$math$grid),
        quadrature_diagnostics=factor$payload$math$diagnostics),
        detail="Profiler run is excluded from speed estimates. Wrapper call counts are physical inclusive calls; line profile retains exact source locations. Never sum overlapping inclusive sections.")
    })
  }
})

if(cfg$phase %in% c("w2","all")) {
  setup <- qoc_sampler_setup(plain)
  for(N in c(48L,1000L,13000L)) local({
    count <- N; label <- paste0("N",N)
    emit(paste0("large_conditional_",label),"Coherent aggregate-only large-order conditional reference",function() {
      f <- qoc_fixture(root,plain,.2); base <- do.call(plain$qfe_update,f)$factor_metadata$payload$statistics
      keys <- c("N","sum_r2_inv","sum_r","sum_v","sum_sr_inv","sum_s","sum_s2_inv")
      for(key in keys) base[[key]] <- base[[key]]*(count/12)
      base <- plain$qsc_validate_stats(base)
      prior <- plain$qfe_gamma_prior(f$prior_g,f$prior_bounds)
      term <- plain$qsc_terms(.2*f$bounds[2],base,.2,f$prior_s[1],f$prior_s[2],prior$log_density)
      ref_fn <- qoc_top_function(file.path(root,"scripts/run_quantile_factor_engine_checks.R"),"reference",plain)
      ref <- ref_fn(term$nu,term$chi,term$psi,12); fine <- ref_fn(term$nu,term$chi,term$psi,16)
      actual <- plain$qsc_gig(term$nu,term$chi,term$psi)
      observed <- c(actual$E_sigma,actual$E_inv_sigma,actual$E_log_sigma)
      expected <- c(fine$mean,fine$inverse,fine$log_mean)
      refinement <- max(abs(c(ref$mean,ref$inverse,ref$log_mean)-expected)/pmax(1,abs(expected)))
      error <- max(abs(observed-expected)/pmax(1,abs(expected)))
      timing <- qoc_repeat(function() plain$qsc_gig(term$nu,term$chi,term$psi))
      rng <- qoc_rng(); setup_timing <- qoc_repeat(function() setup(64L,term$nu,term$chi,term$psi),batch=8L)
      list(pass=error<2e-7 && refinement<1e-9 && max(ref$error,fine$error)<1e-9 &&
        timing$all_repeats_identical && setup_timing$all_repeats_identical && identical(rng,qoc_rng()),
        metrics=list(N=count,parameters=c(nu=term$nu,chi=term$chi,psi=term$psi),
          scaled_error=error,reference_refinement=refinement,reference_integration_error=max(ref$error,fine$error),
          conditional_timing=timing,pure_sampler_setup_timing=setup_timing,
          sampler_prefix_statements=attr(setup,"prefix_statement_count"),backend=actual$backend),
        detail="Synthetic coherent weighted aggregate statistics only; no expanded history or fitted driver. Independent existing centered density reference reused. Setup executes the exact lexical prefix before rejection, positive psi only, with no RNG.")
    })
  })
}

emit("source_preservation","Selected source bytes unchanged",function() list(pass=identical(before_hashes,hashes()),metrics=list(source_sha256=hashes())))
ids <- vapply(rows,`[[`,character(1),"id"); statuses <- vapply(rows,`[[`,character(1),"status")
complete <- !anyDuplicated(ids) && all(required %in% ids) && all(statuses=="pass") && !length(warnings_seen)
w1_complete <- if(cfg$phase=="w2") isTRUE(release$w1_complete) else FALSE
# Explicit IDs, not process completion or inferred row counts, release W1.
w1_ids <- c(unlist(lapply(sprintf("p%02d",round(100*probabilities)),function(tag)
  c(paste("neutrality",tag,c("al","exal"),sep="_"),paste0("independent_kernel_",tag)))),"source_preservation")
if(cfg$phase!="w2") w1_complete <- complete && all(w1_ids %in% ids) && all(statuses[match(w1_ids,ids)]=="pass")
summary <- list(schema_version=1L,configuration=cfg,source_sha256=before_hashes,required_case_ids=required,
  counts=as.list(table(factor(statuses,levels=c("pass","fail","inconclusive")))),warnings=warnings_seen,
  rows=rows,complete=complete,w1_complete=w1_complete,
  scope="Frozen selected-source mathematical component qualification/profile only; no dynamic fit or production-size timing")
jsonlite::write_json(summary,file.path(out,"quantile_optimization_components_summary.json"),auto_unbox=TRUE,pretty=TRUE,digits=17,null="null",na="null")
cat(jsonlite::toJSON(list(complete=complete,w1_complete=w1_complete,counts=summary$counts,output=out),auto_unbox=TRUE),"\n")
quit(status=if(complete) 0L else 1L)
