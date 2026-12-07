#!/usr/bin/env Rscript
# Bounded mathematical primitives only: no model fit, native build, or input fetch.
args <- commandArgs(trailingOnly = TRUE)
arg_value <- function(key, default = NULL) {
  hit <- which(args == key)
  if (!length(hit)) return(default)
  if (length(hit) != 1L || hit == length(args)) stop("Invalid argument: ", key)
  args[hit + 1L]
}
repo <- normalizePath(arg_value("--repo-root", getwd()), mustWork = TRUE)
out_arg <- arg_value("--output-dir")
if (is.null(out_arg)) stop("Supply --output-dir pointing to a new directory outside the worktree.")
if (dir.exists(out_arg) || file.exists(out_arg)) stop("Output directory must be new.")
dir.create(out_arg, recursive = TRUE)
out <- normalizePath(out_arg, mustWork = TRUE)
if (identical(out, repo) || startsWith(out, paste0(repo, "/"))) stop("Output must be outside the worktree.")
source(file.path(repo, "R/model_audit/quantile_stable_moments.R"), local = TRUE)
if (!requireNamespace("jsonlite", quietly = TRUE)) stop("jsonlite is required for evidence output.")
rows <- list()
add <- function(id, status, scope, metric, reference_error = NA_real_, detail = "") {
  rows[[length(rows) + 1L]] <<- list(id = id, status = status, scope = scope,
    metric = metric, reference_error = reference_error, detail = detail)
}
quad <- function(f, lower, upper, tol) {
  stats::integrate(f, lower, upper, rel.tol = tol, abs.tol = tol,
    subdivisions = 1200L, stop.on.error = TRUE)
}

# Independent, normalized positive integrals; neither Mills ratios nor the
# continued fraction occurs in this reference.
tn_reference <- function(z, variance, tol) {
  if (z < 0) {
    a <- -z
    ir <- lapply(0:2, function(r) quad(function(t) t^r * exp(-t - .5*(t/a)^2), 0, Inf, tol))
    mass <- ir[[1L]]$value
    m <- ir[[2L]]$value / (a*mass)
    s <- ir[[3L]]$value / (a^2*mass)
    h <- log(mass/a) + ir[[2L]]$value/mass + .5*ir[[3L]]$value/(a^2*mass)
    lp <- log(mass/a) - .5*a^2 - .5*log(2*pi)
    qerr <- max(vapply(ir, function(x) x$abs.error/max(abs(x$value), .Machine$double.xmin), numeric(1)))
    v <- s-m^2
  } else {
    # Center at the untruncated normal mean and split at zero to retain both sides.
    ir <- lapply(0:2, function(r) {
      f <- function(w) w^r * stats::dnorm(w)
      l <- quad(f, -z, 0, tol); u <- quad(f, 0, Inf, tol)
      list(value = l$value+u$value, abs.error = l$abs.error+u$abs.error)
    })
    mass <- ir[[1L]]$value; mw <- ir[[2L]]$value/mass; sw <- ir[[3L]]$value/mass
    m <- z+mw; s <- z^2+2*z*mw+sw; v <- sw-mw^2
    h <- .5*log(2*pi)+log(mass)+.5*sw; lp <- log(mass)
    qerr <- max(vapply(ir, function(x) x$abs.error, numeric(1)))
  }
  c(mean = sqrt(variance)*m, second = variance*s, variance = variance*v,
    entropy = .5*log(variance)+h, log_normalizer = lp, quadrature_error = qerr)
}
tn_grid <- expand.grid(z = c(-1000,-100,-40,-12,-8,-5,-4.999,-2,0,2,8,40),
  variance = c(.03,1,7))
for (i in seq_len(nrow(tn_grid))) {
  z <- tn_grid$z[i]; v <- tn_grid$variance[i]; id <- sprintf("tn_%02d_z%s_v%s",i,z,v)
  tryCatch({
    actual <- qsm_tn_moments(z*sqrt(v),v)
    coarse <- tn_reference(z,v,1e-10); fine <- tn_reference(z,v,1e-12)
    nm <- c("mean","second","variance","entropy","log_normalizer")
    den <- c(pmax(abs(fine[1:3]),1e-300),1,max(1,abs(fine[5])))
    errors <- abs(unlist(actual[nm])-fine[nm])/den
    refinement <- max(abs(coarse[nm]-fine[nm])/den)
    resolved <- refinement < 2e-9 && fine["quadrature_error"] < 2e-9
    status <- if (!resolved) "INCONCLUSIVE" else if (max(errors) <= 2e-9) "PASS" else "FAIL"
    add(id,status,"TN moments and entropy against normalized quadrature",as.list(errors),
      max(refinement,fine["quadrature_error"]),paste("backend",actual$backend,
        "; first three metrics relative, entropy absolute, log-normalizer scaled; z=mu/sd"))
  }, error=function(e) add(id,"FAIL","TN mathematical primitive",NA_real_,NA_real_,conditionMessage(e)))
}

# Independent IG entropy/log-moment reference: integrate centered log-Gamma
# density of Y=scale/sigma, then include the sigma/w Jacobian exactly once.
ig_reference <- function(shape,scale,tol) {
  root <- sqrt(shape)
  lk <- function(w) -shape*(expm1(w/root)-w/root)
  integrand <- function(w,r) {
    k <- lk(w); y <- exp(k)
    if (r == 1L) y <- w*y
    if (r == 2L) { y <- -k*y; y[!is.finite(k)] <- 0 }
    y[!is.finite(y)] <- 0; y
  }
  ir <- lapply(0:2,function(r) quad(function(w) integrand(w,r),-Inf,Inf,tol))
  mass <- ir[[1L]]$value; ew <- ir[[2L]]$value/mass
  elog <- log(scale)-log(shape)-ew/root
  hw <- log(mass)+ir[[3L]]$value/mass
  c(E_log_sigma=elog,entropy=hw+elog-.5*log(shape),
    quadrature_error=max(vapply(ir,function(x) x$abs.error,numeric(1)))/mass)
}
ig_grid <- expand.grid(shape=c(.7,1.5,2.2,8,50,5000,19502),scale=c(.1,3))
for (i in seq_len(nrow(ig_grid))) {
  a <- ig_grid$shape[i]; b <- ig_grid$scale[i]; id <- sprintf("ig_%02d_a%s_b%s",i,a,b)
  tryCatch({
    f <- qsm_ig_factor(a,b,2,1)
    coarse <- ig_reference(a,b,1e-10); fine <- ig_reference(a,b,1e-12)
    er <- c(E_log_sigma=abs(f$E_log_sigma-fine["E_log_sigma"]),entropy=abs(f$entropy-fine["entropy"]))
    powers <- c(E_inv_sigma=-1,E_sigma=1,E_sigma2=2)
    for (nm in names(powers)) {
      r <- powers[[nm]]
      ref <- if (a > r) exp(r*log(b)+lgamma(a-r)-lgamma(a)) else Inf
      er[nm] <- if (is.infinite(ref)) if (is.infinite(f[[nm]])) 0 else Inf else abs(f[[nm]]/ref-1)
    }
    expected_prior <- 2*log(1)-lgamma(2)-3*fine["E_log_sigma"]-a/b
    er["E_log_prior_sigma"] <- abs(f$E_log_prior_sigma-expected_prior)
    refinement <- max(abs(coarse[1:2]-fine[1:2]),fine["quadrature_error"])
    status <- if (refinement >= 2e-8) "INCONCLUSIVE" else if (max(er) <= 2e-8) "PASS" else "FAIL"
    add(id,status,"Proper IG powers, log moment, normalized prior and entropy",as.list(er),refinement,
      "Log/entropy/prior errors absolute; finite power errors relative; divergent powers must return Inf")
  },error=function(e) add(id,"FAIL","Proper IG mathematical primitive",NA_real_,NA_real_,conditionMessage(e)))
}

# A bounded distributional draw check uses the analytic IG CDF and an explicit
# Dvoretzky-Kiefer-Wolfowitz allowance, rather than replaying the implementation.
tryCatch({
  f <- qsm_ig_factor(8,3,2,1)
  n_draw <- 4096L; alpha <- 1e-6
  set.seed(20261206); actual <- qsm_ig_draw(f,n_draw)
  u <- sort(stats::pgamma(f$scale/actual,shape=f$shape,lower.tail=FALSE))
  ks <- max(seq_len(n_draw)/n_draw-u,u-(seq_len(n_draw)-1)/n_draw)
  allowance <- sqrt(log(2/alpha)/(2*n_draw))
  add("ig_draw_distribution",if (ks <= allowance) "PASS" else "FAIL",
    "Caller-owned RNG and proper IG draw law",list(cdf_supremum=ks,dkw_allowance=allowance),0,
    "4096 fixed-seed draws; DKW alpha=1e-6; a finite distributional check, not model calibration")
  mu <- qsm_tn_moments(c(-40,0,8),1)
  scalar <- qsm_tn_moments(c(-40,0,8),c(1,1,1))
  add("tn_scalar_broadcast",if (identical(mu,scalar)) "PASS" else "FAIL",
    "Vectorization contract",0,0,"Scalar variance must equal repeated variance input")
  bad <- list(function() qsm_tn_moments(0,0),function() qsm_tn_moments(c(0,1),c(1,2,3)),
    function() qsm_ig_factor(0,1),function() qsm_ig_draw(f,1.5))
  rejects <- vapply(bad,function(fn) inherits(tryCatch(fn(),error=identity),"error"),logical(1))
  add("invalid_inputs_rejected",if (all(rejects)) "PASS" else "FAIL",
    "Explicit domain failure without silent floors",sum(rejects),0,"Four invalid shape/length/variance/draw-count cases")
  a <- 8; b <- 3; proper <- qsm_ig_factor(a,b)
  add("al_point_vs_proper",if (proper$E_sigma != b/a && abs(proper$E_inv_sigma-a/b)<1e-15) "PASS" else "FAIL",
    "Legacy AL point and proper IG are different factor choices",
    list(legacy_point=b/a,proper_mean=proper$E_sigma,native_sigma_mode=b/(a+1),
      inverse_mean=proper$E_inv_sigma,mean_inverse_product=proper$E_sigma*proper$E_inv_sigma),0,
    "b/a is reciprocal E[1/sigma] and log-scale mode; not E[sigma] or native-sigma mode")
},error=function(e) add("contracts","FAIL","Mathematical API contract",NA_real_,NA_real_,conditionMessage(e)))

json_lines <- vapply(rows,function(x) jsonlite::toJSON(x,auto_unbox=TRUE,digits=17,na="null",null="null"),character(1))
writeLines(json_lines,file.path(out,"stable_moments_evidence.jsonl"))
counts <- table(factor(vapply(rows,`[[`,character(1),"status"),levels=c("PASS","FAIL","INCONCLUSIVE")))
summary <- list(scope="Bounded mathematical primitive audit; no fitted model or forecasting evidence",
  counts=as.list(counts),rows=rows,helper_md5=unname(tools::md5sum(file.path(repo,"R/model_audit/quantile_stable_moments.R"))),
  R_version=R.version.string,complete=!any(counts[c("FAIL","INCONCLUSIVE")] > 0))
jsonlite::write_json(summary,file.path(out,"stable_moments_summary.json"),auto_unbox=TRUE,pretty=TRUE,digits=17,na="null",null="null")
cat(jsonlite::toJSON(list(counts=as.list(counts),output_dir=out),auto_unbox=TRUE),"\n")
quit(status=if (counts[["FAIL"]] > 0) 1L else if (counts[["INCONCLUSIVE"]] > 0) 2L else 0L)
