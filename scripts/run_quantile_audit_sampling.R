#!/usr/bin/env Rscript
# Baseline CLI (central execution only): Rscript --vanilla SCRIPT
#   --root WORKTREE --runtime AUDIT_RUNTIME --output NEW_EXTERNAL_DIRECTORY
# Compiles the pinned production samplers with the actual legacy flags. Shared
# cache: RUNTIME/integration/native_cache/BASENAME_SHA. No fits or driver bodies.

args <- commandArgs(TRUE)
if (length(args) != 6L || !identical(args[c(1L,3L,5L)], c("--root","--runtime","--output"))) stop("Usage: --root WORKTREE --runtime AUDIT_RUNTIME --output NEW_EXTERNAL_DIRECTORY")
root <- normalizePath(args[[2L]], mustWork = TRUE)
runtime <- normalizePath(args[[4L]], mustWork = TRUE)
out <- normalizePath(args[[6L]], mustWork = FALSE)
if (identical(root,out) || startsWith(out,paste0(root,"/"))) stop("Output must be external to source worktree")
if (dir.exists(out) && length(list.files(out,all.files=TRUE,no..=TRUE))) stop("Use a fresh empty output directory")
for (pkg in c("Rcpp","RcppArmadillo","BH","jsonlite")) if (!requireNamespace(pkg,quietly=TRUE)) stop("Required package: ",pkg)
if (!nzchar(Sys.which("sha256sum"))) stop("sha256sum required")
dir.create(out,recursive=TRUE,showWarnings=FALSE)
sha <- function(path) substr(system2(Sys.which("sha256sum"),shQuote(normalizePath(path,mustWork=TRUE)),stdout=TRUE)[[1L]],1L,64L)
write_json <- function(x,path) jsonlite::write_json(x,path,pretty=TRUE,auto_unbox=TRUE,null="null",na="null",digits=17)
rows <- list(); seed_ledger <- list(); timings <- list(); start_all <- proc.time()[[3L]]
manifest <- list()
save_evidence <- function() write_json(list(schema_version=1L,audit_type="pinned_native_sampling_contracts",rows=rows,
  manifest=manifest,timings=timings,seed_ledger=seed_ledger,
  interpretation="Isolated marginal and joint RNG/sampling-law checks. No model fitting, posterior calibration or publication replacement is inferred."),file.path(out,"sampling_contracts.json"))
add <- function(id,ok,scope,detail,metrics=list(),status=NULL) {
  rows[[length(rows)+1L]] <<- list(id=id,status=if(is.null(status)) if(isTRUE(ok)) "pass" else "fail" else status,
    scope=scope,detail=detail,metrics=metrics)
  save_evidence()
}
safe <- function(id,work) tryCatch(work(),error=function(e) add(id,FALSE,"sampling harness","Required sampling evidence did not complete",list(error=conditionMessage(e)),"error"))

# Select only literal compiler-setting calls; never evaluate the legacy file.
legacy_path <- file.path(root,"DISC_Optimal_Synth_Ranges_W.r")
legacy_ast <- parse(legacy_path,keep.source=FALSE)
flags <- list()
for (expr in as.list(legacy_ast)) if (is.call(expr) && identical(expr[[1L]],as.name("Sys.setenv"))) {
  values <- as.list(expr)[-1L]
  for (key in intersect(names(values),c("PKG_CXXFLAGS","PKG_LIBS"))) {
    if (!is.character(values[[key]]) || length(values[[key]]) != 1L) stop("Nonliteral legacy compilation flags")
    flags[[key]] <- values[[key]]
  }
}
if (!identical(sort(names(flags)),sort(c("PKG_CXXFLAGS","PKG_LIBS")))) stop("Could not identify exact legacy compilation flags")
do.call(Sys.setenv,c(flags,list(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")))
native <- new.env(parent=globalenv()); cache <- list(); compile_start <- proc.time()[[3L]]
manifest <- list(compilation_flags=flags,compile_status="pending",source_manifest=lapply(c("sampling_exal.cpp","sampling_truncnorm.cpp","DISC_Optimal_Synth_Ranges_W.r","scripts/run_quantile_audit_sampling.R"),function(p)list(path=p,sha256=sha(file.path(root,p)))))
save_evidence()
compile_error <- NULL
for (name in c("sampling_exal.cpp","sampling_truncnorm.cpp")) {
  source <- normalizePath(file.path(root,name),mustWork=TRUE)
  path <- file.path(runtime,"integration/native_cache",paste0(name,"_",sha(source)))
  dir.create(path,recursive=TRUE,showWarnings=FALSE)
  tryCatch(Rcpp::sourceCpp(source,env=native,cacheDir=path,rebuild=FALSE),error=function(e) compile_error <<- conditionMessage(e))
  cache[[name]] <- list(source_path=source,source_sha256=sha(source),cache_path=path)
  if (!is.null(compile_error)) break
}
timings$compile_or_cache_seconds <- proc.time()[[3L]]-compile_start
if (!is.null(compile_error)) {
  manifest$compile_status <- "failed"; manifest$cache <- cache
  add("NATIVE_COMPILATION",FALSE,"pinned production source compilation","Sampler compilation/cache load did not complete",list(error=compile_error),"error")
  quit(status=2L)
}
dlls <- lapply(getLoadedDLLs(),function(x) x[["path"]])
dlls <- unname(Filter(function(p) startsWith(p,file.path(runtime,"integration/native_cache")),dlls))
manifest <- list(source_manifest=lapply(c("sampling_exal.cpp","sampling_truncnorm.cpp","DISC_Optimal_Synth_Ranges_W.r","scripts/run_quantile_audit_sampling.R"),function(p)list(path=p,sha256=sha(file.path(root,p)))),
  compilation_flags=flags,compile_status="completed",cache=cache,loaded_dlls=lapply(dlls,function(p)list(path=p,sha256=sha(p))),
  packages=lapply(c("Rcpp","RcppArmadillo","BH","jsonlite"),function(p)list(name=p,version=as.character(utils::packageVersion(p)),path=find.package(p))),
  environment=as.list(Sys.getenv(c("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","PKG_CXXFLAGS","PKG_LIBS"))),
  stream_law=list(algorithm="splitmix64_call_stream_v1",call_counter="one per function stream, consumed before OpenMP",first_call="historical base/function/thread seed mapping retained at counter zero",later_calls="counter-derived substreams",thread_scope="replay is for a fixed thread count/schedule; this audit pins one thread"),
  rng_kind=RNGkind(),native_exports=sort(ls(native)),
  native_state_api=list(exal_setter=exists("set_sampling_exal_seed",native,inherits=FALSE),truncnorm_setter=exists("set_sampling_truncnorm_seed",native,inherits=FALSE),
    getter_exports=grep("(get|state)",ls(native),value=TRUE)))
save_evidence()
RNGkind("Mersenne-Twister","Inversion","Rejection")
reset <- function(seed=20261206) {
  set.seed(seed); native$set_sampling_exal_seed(seed); native$set_sampling_truncnorm_seed(seed)
}
reset()
checks_start <- proc.time()[[3L]]

# Independent quadrature references use log-coordinate GIG kernels and the
# normalized Gaussian density; they do not call the production moment code.
gig_moment <- function(order,lambda,chi,psi) {
  center <- log((lambda+sqrt(lambda^2+chi*psi))/psi)
  logk <- function(z) lambda*z-.5*(chi*exp(-z)+psi*exp(z))
  anchor <- logk(center)
  den <- stats::integrate(function(z)exp(logk(z)-anchor),center-25,center+25,rel.tol=1e-10)$value
  stats::integrate(function(z)exp(order*z+logk(z)-anchor),center-25,center+25,rel.tol=1e-9)$value/den
}
tn_moment <- function(order,mu,var) {
  lognorm <- stats::pnorm(mu/sqrt(var),log.p=TRUE)
  stats::integrate(function(x) x^order*exp(stats::dnorm(x,mu,sqrt(var),log=TRUE)-lognorm),0,Inf,rel.tol=1e-10)$value
}
moment_metrics <- function(draws,reference) {
  n <- length(draws); m1 <- reference[[1L]]; m2 <- reference[[2L]]; m4 <- reference[[3L]]
  se <- c(sqrt(max(m2-m1^2,0)/n),sqrt(max(m4-m2^2,0)/n))
  observed <- c(mean(draws),mean(draws^2)); expected <- c(m1,m2)
  list(n=n,observed=observed,expected=expected,standard_errors=se,z=abs(observed-expected)/pmax(se,1e-12),finite=all(is.finite(draws)))
}
safe("NATIVE_TN_MOMENTS",function() {
  n <- 40000L; mus <- c(-8,-1,.6,3); vars <- c(1,.7,1.2,.5)
  reset(); x <- native$sample_truncnorm_icdf(n,length(mus),mus,vars)
  cases <- lapply(seq_along(mus),function(i) {
    ref <- vapply(c(1,2,4),tn_moment,numeric(1),mu=mus[i],var=vars[i])
    c(list(mu=mus[i],variance=vars[i]),moment_metrics(x[,i],ref))
  })
  ok <- all(x>=0) && all(vapply(cases,function(z)z$finite && max(z$z)<6,logical(1)))
  add("NATIVE_TN_MOMENTS",ok,"native lower-TN marginals, including alpha=8 tail","First/second moments agree with independent density quadrature within six Monte Carlo standard errors",list(cases=cases))
  reset(); alias <- native$sample_truncnorm(n,length(mus),mus,vars)
  add("NATIVE_TN_ALIAS",identical(x,alias),"runtime alias binding","Backward-compatible sample_truncnorm delegates to the ICDF/tail sampler",list(equal=identical(x,alias)))
})
safe("NATIVE_TN_REJECT_MOMENTS",function() {
  n <- 30000L; mus <- c(-.5,.8); vars <- c(.7,1.3)
  reset(); x <- native$sample_truncnorm_reject(n,2L,mus,vars)
  cases <- lapply(1:2,function(i) moment_metrics(x[,i],vapply(c(1,2,4),tn_moment,numeric(1),mu=mus[i],var=vars[i])))
  add("NATIVE_TN_REJECT_MOMENTS",all(x>=0) && all(vapply(cases,function(z)z$finite && max(z$z)<6,logical(1))),"native rejection-TN marginals","Moderate truncation only; no impractical extreme-tail rejection fixture",list(cases=cases))
})
safe("NATIVE_GIG_MOMENTS",function() {
  n <- 40000L; lambda <- .5; psi <- 2.3; chi <- c(.3,2,6)
  reset(); x <- native$sample_gig_devroye_vector(n,lambda,psi,chi)
  cases <- lapply(seq_along(chi),function(i) c(list(lambda=lambda,chi=chi[i],psi=psi),
    moment_metrics(x[,i],vapply(c(1,2,4),gig_moment,numeric(1),lambda=lambda,chi=chi[i],psi=psi))))
  add("NATIVE_GIG_MOMENTS",all(x>0) && all(vapply(cases,function(z)z$finite && max(z$z)<6,logical(1))),"native production lambda=.5 GIG marginals","Devroye draws versus independent log-kernel quadrature",list(cases=cases))
})

covariance <- matrix(c(1,.6,-.2,.6,1.7,.45,-.2,.45,1.2),3L,byrow=TRUE)
means <- cbind(c(.2,-.3,.7),c(-.4,.6,.1))
cov_cube <- array(rep(covariance,2L),c(3L,3L,2L))
safe("NATIVE_MVN_COVARIANCE_ROOT",function() {
  n <- 40000L
  api <- list(U=function() native$sample_multivariate_normal(n,2L,cov_cube,means,3L,0L),M=function() native$DISC_sample_multivariate_normal(n,2L,cov_cube,means,3L))
  cases <- list()
  for (name in names(api)) {
    reset(); x <- api[[name]]()
    for(t in 1:2) {
      z <- base::t(x[,t,]); empirical <- stats::cov(z)
      mean_se <- sqrt(diag(covariance)/n)
      cov_se <- sqrt((outer(diag(covariance),diag(covariance))+covariance^2)/(n-1))
      cases[[paste(name,t,sep="/")]] <- list(mean=colMeans(z),expected_mean=means[,t],covariance=empirical,expected_covariance=covariance,
        max_mean_z=max(abs(colMeans(z)-means[,t])/mean_se),max_covariance_z=max(abs(empirical-covariance)/cov_se))
    }
  }
  add("NATIVE_MVN_COVARIANCE_ROOT",all(vapply(cases,function(z)max(z$max_mean_z,z$max_covariance_z)<6,logical(1))),"both exported state-draw APIs/non-diagonal covariance","L z must have covariance S; a transposed root would change this fixture",list(cases=cases,eigenvalues=eigen(covariance,symmetric=TRUE,only.values=TRUE)$values))
})

# An independent prior-generative H~half-N(0,1), U~Exp(mean=sigma) fixture.
# This does not reuse posterior-fitted auxiliary variables for a new observation.
g_ref <- function(gamma) exp(log(2)+stats::pnorm(-abs(gamma),log.p=TRUE)+gamma^2/2)
bound <- function(target) {
  hi <- 1
  while(g_ref(hi)>target) hi <- hi*2
  stats::uniroot(function(x)g_ref(x)-target,c(0,hi),tol=1e-11)$root
}
shape_ref <- function(p0,gamma) {
  tau <- if(gamma<0) 1-(1-p0)/g_ref(gamma) else p0/g_ref(gamma)
  list(tau=tau,C=1/(as.numeric(gamma>0)-tau))
}
cdf_ref <- function(x,mu,sigma,p0,gamma) {
  shape <- shape_ref(p0,gamma); tau <- shape$tau
  f <- function(h) {
    z <- (x-mu)/sigma-shape$C*abs(gamma)*h
    # pmin/pmax avoid evaluating overflowing unused vectorized branches.
    ald <- ifelse(z<0,tau*exp((1-tau)*pmin(z,0)),1-(1-tau)*exp(-tau*pmax(z,0)))
    2*stats::dnorm(h)*ald
  }
  stats::integrate(f,0,Inf,rel.tol=1e-9,subdivisions=300L)$value
}
probs <- c(.05,.20,.35,.50,.65,.80,.95)
for (prob in probs) for (law in c("al","exal_positive","exal_negative")) local({
  p0 <- prob; family <- law; id <- sprintf("NEWOBS_CDF_%s_q%02d",family,round(100*p0))
  safe(id,function() {
    n <- 40000L; mu <- .4; sigma <- 1.3
    gamma <- switch(family,al=0,exal_positive=.3*bound(p0),exal_negative=-.3*bound(1-p0))
    shape <- shape_ref(p0,gamma)
    if (!(shape$tau>0 && shape$tau<1)) stop("Independent fixture outside gamma support")
    reset(); half <- abs(stats::rnorm(n)); exponential <- stats::rexp(n,rate=1/sigma)
    theta <- array(mu,c(1L,1L,n)); F <- array(1,c(1L,1L,1L)); sig <- matrix(sigma,1L,n); gam <- matrix(gamma,1L,n)
    hs <- array(half,c(1L,1L,n)); us <- array(exponential,c(1L,1L,n))
    direct <- as.numeric(native$samp_post_pred(n,1L,1L,0L,theta,F,sig,p0,gam,hs))
    augmented <- as.numeric(native$samp_post_pred_extended(n,1L,1L,0L,theta,F,sig,p0,gam,hs,us))
    points <- mu+sigma*c(-2,0,2); expected <- vapply(points,cdf_ref,numeric(1),mu=mu,sigma=sigma,p0=p0,gamma=gamma)
    observed <- rbind(direct=vapply(points,function(x)mean(direct<=x),numeric(1)),augmented=vapply(points,function(x)mean(augmented<=x),numeric(1)))
    se <- sqrt(expected*(1-expected)/n); z <- sweep(abs(sweep(observed,2,expected,"-")),2,pmax(se,1/n),"/")
    quantile_error <- abs(expected[2L]-p0)
    add(id,all(is.finite(c(direct,augmented))) && max(z)<6 && quantile_error<1e-8,"fixed-parameter independent new-observation law",
      "Direct AL convolution and native Normal/Exponential augmentation match half-normal-integrated CDFs at all three probes; six binomial SE tolerance",
      list(n=n,p0=p0,gamma=gamma,tau=shape$tau,mu=mu,sigma=sigma,points=points,expected_cdf=expected,empirical_cdf=observed,binomial_se=se,z=z,quantile_identity_error=quantile_error,
        auxiliaries="fresh independent generative half-normal and Exp(mean=sigma), not fitted latent factors"))
  })
})

# Small actual API witnesses. All reset/repeat/changed-seed calls have identical
# statistical arguments, so repeated equality diagnoses joint stream reuse.
n_rng <- 512L
theta_rng <- array(0,c(1L,1L,n_rng)); F_rng <- array(1,c(1L,1L,1L))
sig_rng <- matrix(1,1L,n_rng); gam_rng <- matrix(.2,1L,n_rng); h_rng <- array(.7,c(1L,1L,n_rng)); u_rng <- array(.8,c(1L,1L,n_rng))
apis <- list(
  tn_icdf=function()native$sample_truncnorm_icdf(n_rng,2L,c(.2,.7),c(1,.8)),
  tn_reject=function()native$sample_truncnorm_reject(n_rng,2L,c(.2,.7),c(1,.8)),
  gig_R_stream=function()native$sample_gig_devroye_vector(n_rng,.5,2,c(.7,1.4)),
  state_U=function()native$sample_multivariate_normal(n_rng,2L,cov_cube,means,3L,0L),
  state_M=function()native$DISC_sample_multivariate_normal(n_rng,2L,cov_cube,means,3L),
  predictive_direct=function()native$samp_post_pred(n_rng,1L,1L,0L,theta_rng,F_rng,sig_rng,.35,gam_rng,h_rng),
  predictive_augmented=function()native$samp_post_pred_extended(n_rng,1L,1L,0L,theta_rng,F_rng,sig_rng,.35,gam_rng,h_rng,u_rng),
  predictive_synthesis=function()native$samp_post_pred_synth(n_rng,1L,1L,1L,theta_rng,F_rng,sig_rng,.35,gam_rng,list(h_rng)))
for (name in names(apis)) local({
  api_name <- name; fn <- apis[[name]]; id <- paste0("RNG_",api_name)
  safe(id,function() {
    reset(271828); seed_before <- .Random.seed; first <- fn(); seed_after_first <- .Random.seed
    second <- fn(); seed_after_second <- .Random.seed
    reset(271828); replay <- fn()
    reset(271829); changed <- fn()
    metrics <- list(reset_replay_equal=identical(first,replay),changed_seed_changes_draws=!identical(first,changed),
      consecutive_calls_equal=identical(first,second),r_state_advances_first=!identical(seed_before,seed_after_first),r_state_advances_second=!identical(seed_after_first,seed_after_second),
      same_seed_without_reset_meaning="base seed remains fixed while a fresh joint sample should consume the next stream segment")
    seed_ledger[[api_name]] <<- metrics
    add(paste0(id,"_RESET_CHANGE"),metrics$reset_replay_equal && metrics$changed_seed_changes_draws,"native/R seed replay contract","Reset reproduces draws; changing the declared seed changes draws",metrics)
    add(paste0(id,"_CONSECUTIVE_CALLS"),!metrics$consecutive_calls_equal,"joint-law stream advancement","Consecutive calls with unchanged base seed must consume distinct draws; marginal moment validity alone does not establish the joint law",metrics)
  })
})

safe("RNG_SOURCE_CALL_INDEPENDENCE",function() {
  n <- 6000L; reset(314159)
  a <- as.numeric(native$sample_truncnorm_icdf(n,1L,.2,1))
  b <- as.numeric(native$sample_truncnorm_icdf(n,1L,.8,1))
  pit <- function(x,mu) (stats::pnorm(x-mu)-stats::pnorm(-mu))/stats::pnorm(mu)
  tn_corr <- stats::cor(pit(a,.2),pit(b,.8))
  S <- array(c(1,.5,.5,1.3),c(2L,2L,1L)); ma <- matrix(c(0,.4),2L); mb <- ma+1
  reset(314159)
  xa <- native$DISC_sample_multivariate_normal(n,1L,S,ma,2L)
  xb <- native$DISC_sample_multivariate_normal(n,1L,S,mb,2L)
  mvn_corr <- stats::cor(as.numeric(xa[1,1,]-ma[1,1]),as.numeric(xb[1,1,]-mb[1,1]))
  cutoff <- 6/sqrt(n)
  add("RNG_SOURCE_CALL_INDEPENDENCE",abs(tn_corr)<cutoff && abs(mvn_corr)<cutoff,"joint draws across source/function invocations",
    "Changing a source's location must not reuse an identical underlying uniform or state-normal sequence",list(n=n,tn_pit_correlation=tn_corr,mvn_centered_correlation=mvn_corr,six_se_cutoff=cutoff))
})
safe("RNG_MODULE_AND_R_INDEPENDENCE",function() {
  reset(161803); first <- native$sample_truncnorm_icdf(1000L,1L,.3,1)
  reset(161803); native$set_sampling_exal_seed(999); second <- native$sample_truncnorm_icdf(1000L,1L,.3,1)
  reset(161803); r_before <- .Random.seed; invisible(native$sample_truncnorm_icdf(20L,1L,.3,1)); r_after <- .Random.seed
  set.seed(123); gig1 <- native$sample_gig_devroye_vector(1000L,.5,2,c(1))
  set.seed(123); native$set_sampling_exal_seed(999); native$set_sampling_truncnorm_seed(998); gig2 <- native$sample_gig_devroye_vector(1000L,.5,2,c(1))
  reset(161803); native_a <- native$sample_truncnorm_icdf(1000L,1L,.3,1)
  native$set_sampling_truncnorm_seed(161803); set.seed(17); native_b <- native$sample_truncnorm_icdf(1000L,1L,.3,1)
  metric <- list(exal_seed_does_not_reset_TN=identical(first,second),TN_does_not_advance_R=identical(r_before,r_after),
    native_setters_do_not_reset_R_GIG=identical(gig1,gig2),R_seed_does_not_reset_native_TN=identical(native_a,native_b))
  add("RNG_MODULE_AND_R_INDEPENDENCE",all(unlist(metric)),"separate RNG ownership","R-driven GIG and two Boost modules retain separate seed ownership",metric)
})
state_functions <- c("get_sampling_exal_state","set_sampling_exal_state","get_sampling_truncnorm_state","set_sampling_truncnorm_state")
have_state_api <- all(vapply(state_functions,exists,logical(1),envir=native,inherits=FALSE))
if (!have_state_api) {
  add("RNG_EXPLICIT_STATE_API",FALSE,"explicit native stream state","Checkpoint/restore APIs are required for the corrected per-call stream law",list(required=state_functions),"error")
} else {
  capture <- function() list(exal=native$get_sampling_exal_state(),truncnorm=native$get_sampling_truncnorm_state(),R=.Random.seed)
  restore <- function(state) {
    native$set_sampling_exal_state(state$exal); native$set_sampling_truncnorm_state(state$truncnorm)
    assign(".Random.seed",state$R,envir=globalenv())
  }
  safe("RNG_STATE_CHECKPOINT_REPLAY",function() {
    reset(424242); invisible(apis$tn_icdf()); invisible(apis$state_M())
    checkpoint <- capture()
    sequence <- function() list(TN=apis$tn_icdf(),M=apis$state_M(),prediction=apis$predictive_augmented(),GIG=apis$gig_R_stream())
    first <- sequence(); first_state <- capture()
    restore(checkpoint); replay <- sequence(); replay_state <- capture()
    add("RNG_STATE_CHECKPOINT_REPLAY",identical(first,replay) && identical(first_state,replay_state),"explicit native plus separate R checkpoint",
      "Restoring both module states and the separately captured R state reproduces an interleaved sequence exactly",list(draws_identical=identical(first,replay),terminal_states_identical=identical(first_state,replay_state),checkpoint_native=list(exal=checkpoint$exal,truncnorm=checkpoint$truncnorm),terminal_native=list(exal=first_state$exal,truncnorm=first_state$truncnorm)))
  })
  safe("RNG_STREAM_INTERLEAVING",function() {
    reset(515151); m_first <- apis$state_M(); m_second <- apis$state_M()
    reset(515151); mixed_first <- apis$state_M()
    invisible(apis$tn_icdf()); invisible(apis$predictive_direct()); invisible(apis$state_U()); invisible(apis$gig_R_stream())
    mixed_second <- apis$state_M()
    reset(515151); tn_first <- apis$tn_icdf(); tn_second <- apis$tn_icdf()
    reset(515151); alias_first <- native$sample_truncnorm(n_rng,2L,c(.2,.7),c(1,.8))
    invisible(apis$state_M()); invisible(apis$gig_R_stream()); alias_second <- apis$tn_icdf()
    metric <- list(M_first_identical=identical(m_first,mixed_first),M_second_identical=identical(m_second,mixed_second),
      TN_alias_first_identical=identical(tn_first,alias_first),TN_after_other_streams_identical=identical(tn_second,alias_second),TN_call_counts=native$get_sampling_truncnorm_state()$call_counts)
    add("RNG_STREAM_INTERLEAVING",all(unlist(metric[1:4])) && identical(metric$TN_call_counts,"2"),"per-function streams and module ownership",
      "Unrelated stream calls preserve a stream's next draw; the TN alias consumes exactly one shared stream call",metric)
  })
  safe("RNG_STATE_COUNTER_BOOKKEEPING",function() {
    stream <- c(tn_icdf=7001L,tn_reject=1001L,gig_R_stream=NA_integer_,state_U=2001L,state_M=6001L,predictive_direct=3001L,predictive_augmented=5001L,predictive_synthesis=4001L)
    cases <- list()
    for (name in names(apis)) {
      reset(626262); invisible(apis[[name]]()); state <- capture()
      ids <- c(state$exal$stream_ids,state$truncnorm$stream_ids)
      actual <- c(state$exal$call_counts,state$truncnorm$call_counts)
      expected <- rep("0",length(ids)); if(!is.na(stream[[name]])) expected[ids==stream[[name]]] <- "1"
      cases[[name]] <- list(actual=actual,expected=expected,stream_ids=ids,equal=identical(actual,expected))
    }
    reset(626262)
    invisible(native$generate_samples_ext(n_rng,1L,1L,0L,F_rng,array(1,c(1L,1L,1L)),matrix(0,1L,1L),sig_rng,.35,gam_rng,h_rng,u_rng))
    wrapper_state <- native$get_sampling_exal_state(); wrapper_expected <- rep("0",6L); wrapper_expected[wrapper_state$stream_ids %in% c(2001L,5001L)] <- "1"
    add("RNG_STATE_COUNTER_BOOKKEEPING",all(vapply(cases,`[[`,logical(1),"equal")) && identical(wrapper_state$call_counts,wrapper_expected),"state counters at actual API boundaries",
      "Each Boost API consumes one matching stream counter; R-GIG consumes none, and a combined state/prediction wrapper consumes its two streams",list(cases=cases,wrapper_actual=wrapper_state$call_counts,wrapper_expected=wrapper_expected))
  })
  safe("RNG_STATE_EXACT_UINT64",function() {
    reset(737373); original <- capture(); wide <- original
    wide$exal$base_seed <- "9007199254740993"; wide$truncnorm$base_seed <- "9007199254740995"
    wide$exal$call_counts[] <- "9007199254740997"; wide$truncnorm$call_counts[] <- "9007199254740999"
    restore(wide); roundtrip <- capture(); restore(original)
    add("RNG_STATE_EXACT_UINT64",identical(wide,roundtrip),"exact state serialization",
      "Unsigned decimal strings preserve seed/counter values above R's exact-double integer range",list(roundtrip_identical=identical(wide,roundtrip),exal=roundtrip$exal,truncnorm=roundtrip$truncnorm))
  })
  safe("RNG_STATE_INVALID_RESTORE_ATOMIC",function() {
    reset(848484); original <- capture(); outcomes <- list()
    for (module in c("exal","truncnorm")) {
      setter <- native[[paste0("set_sampling_",module,"_state")]]
      for (kind in c("negative_counter","overflow_counter","missing_field","wrong_module")) {
        bad <- original[[module]]
        if(kind=="negative_counter") bad$call_counts[[1L]] <- "-1"
        if(kind=="overflow_counter") bad$call_counts[[1L]] <- "18446744073709551616"
        if(kind=="missing_field") bad$algorithm <- NULL
        if(kind=="wrong_module") bad$module <- "foreign_module"
        rejected <- tryCatch({setter(bad);FALSE},error=function(e)TRUE)
        outcomes[[paste(module,kind,sep="/")]] <- list(rejected=rejected,state_unchanged=identical(original,capture()))
      }
    }
    add("RNG_STATE_INVALID_RESTORE_ATOMIC",all(vapply(outcomes,function(z)z$rejected && z$state_unchanged,logical(1))),"state validation transaction",
      "Malformed or incompatible checkpoints are rejected without changing either native module or R state",list(cases=outcomes))
  })
}
timings$check_seconds <- proc.time()[[3L]]-checks_start
timings$total_seconds <- proc.time()[[3L]]-start_all
save_evidence()
if (any(vapply(rows,function(x)identical(x$status,"error"),logical(1)))) quit(status=2L)
# Known baseline contract failures are durable evidence, not harness failure.
