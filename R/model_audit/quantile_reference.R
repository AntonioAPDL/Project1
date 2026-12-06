# Small independent references and source-only function extraction for audit tests.
# Parsing an expression does not run it. Only requested function assignments are
# evaluated; enclosing script bodies, source(), package attachment and fit loops
# are never executed. Calls nested inside function bodies are not executed either.
model_audit_extract_functions <- function(path, names, envir = new.env(parent = baseenv()), occurrence = 1L) {
  expr <- parse(path, keep.source = FALSE)
  hits <- setNames(lapply(names, function(x) list()), names)
  walk <- function(x) {
    if (!(is.call(x) || is.expression(x) || is.pairlist(x))) return(invisible(NULL))
    if (is.call(x) && length(x) >= 3L && is.symbol(x[[1L]]) &&
        as.character(x[[1L]]) %in% c("<-", "=") && is.symbol(x[[2L]]) &&
        is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("function"))) {
      n <- as.character(x[[2L]])
      if (n %in% names) hits[[n]][[length(hits[[n]]) + 1L]] <<- x
    }
    for (i in seq_along(x)) {
      if (identical(x[[i]], quote(expr = ))) next
      if (!is.symbol(x[[i]])) walk(x[[i]])
    }
    invisible(NULL)
  }
  walk(expr)
  for (n in names) {
    if (length(hits[[n]]) < occurrence) stop("Function not found: ", n, " in ", path)
    eval(hits[[n]][[occurrence]], envir = envir)
  }
  envir
}

# Independent integration in log coordinates avoids hard-coded moment formulae.
model_audit_gig_integral <- function(lambda, chi, psi, transform = identity) {
  mode <- log((lambda + sqrt(lambda^2 + chi * psi)) / psi)
  logkernel <- function(z) lambda * z - 0.5 * (chi * exp(-z) + psi * exp(z))
  anchor <- logkernel(mode)
  density <- function(z) exp(logkernel(z) - anchor)
  lower <- mode - 25
  upper <- mode + 25
  den <- stats::integrate(density, lower, upper, rel.tol = 1e-10)$value
  stats::integrate(function(z) transform(exp(z)) * density(z), lower, upper,
                   rel.tol = 1e-9)$value / den
}

model_audit_truncnorm_integral <- function(mu, var) {
  norm <- stats::pnorm(mu / sqrt(var))
  density <- function(x) stats::dnorm(x, mu, sqrt(var)) / norm
  first <- stats::integrate(function(x) x * density(x), 0, Inf, rel.tol = 1e-10)$value
  second <- stats::integrate(function(x) x^2 * density(x), 0, Inf, rel.tol = 1e-10)$value
  entropy <- stats::integrate(function(x) {
    logd <- stats::dnorm(x, mu, sqrt(var), log = TRUE) - log(norm)
    ifelse(is.finite(logd), -exp(logd) * logd, 0)
  }, 0, Inf, rel.tol = 1e-10)$value
  list(mean = first, second = second, entropy = entropy)
}

# Independent Gaussian state posterior with identity transitions. Used solely as
# reference for the quantile model's conditionally Gaussian state update.
model_audit_quantile_dense_gaussian <- function(y, F, R, q_diag, m0, C0) {
  Tn <- length(y); d <- length(m0); n <- d * Tn
  precision <- matrix(0, n, n); rhs <- numeric(n)
  idx <- function(t) seq.int((t - 1L) * d + 1L, t * d)
  Qinv <- solve(diag(q_diag, d)); prior_inv <- solve(C0 + diag(q_diag, d))
  precision[idx(1), idx(1)] <- prior_inv
  rhs[idx(1)] <- prior_inv %*% m0
  if (Tn > 1) for (t in 2:Tn) {
    i <- idx(t); j <- idx(t - 1)
    precision[i, i] <- precision[i, i] + Qinv
    precision[j, j] <- precision[j, j] + Qinv
    precision[i, j] <- precision[i, j] - Qinv
    precision[j, i] <- precision[j, i] - Qinv
  }
  for (t in seq_len(Tn)) {
    i <- idx(t); f <- F[t, ]
    precision[i, i] <- precision[i, i] + tcrossprod(f) / R[t]
    rhs[i] <- rhs[i] + f * y[t] / R[t]
  }
  covariance <- solve(precision)
  list(mean = matrix(covariance %*% rhs, nrow = d), covariance = covariance)
}

# Bounded benchmark of the actual legacy univariate non-conjugate update.
# Its other variational factors are frozen at explicit synthetic moments: this
# assesses a 2D coordinate posterior, not a full dynamic model posterior.
model_audit_quantile_ld_benchmark <- function(repo_root, grid_n = 121L, width = 9) {
  e <- new.env(parent = globalenv())
  model_audit_extract_functions(file.path(repo_root, "OptimalModelSLexAL.r"),
    c("log.g", "L.fn", "U.fn", "p.fn", "A.fn", "B.fn", "C.fn", "PriorGammaDens",
      "update_gamma_sigma", "gamma_from_theta", "dq_transf"), e)
  e$UNIV_AL_MODE <- FALSE; e$hessian <- numDeriv::hessian
  e$p0 <- .25; e$L <- e$L.fn(e$p0); e$U <- e$U.fn(e$p0)
  e$LL <- min(e$L + .01, 0); e$UU <- max(e$U - .01, 0)
  e$prior_g <- c(.7,.15,8); e$prior_s <- c(12,3.3)
  n <- 20L; e$nn <- n
  e$exps <- .2*sin(seq_len(n)/3); e$exps2 <- e$exps^2 + .015
  e$uts <- rep(.3,n); e$inv.uts <- rep(4,n)
  e$sts <- rep(.7,n); e$sts2 <- rep(.65,n)
  e$y <- e$exps + e$A.fn(e$p0,.7)*.3 + e$C.fn(e$p0,.7)*.3*.7*.7 +
    .3*cos(seq_len(n)*1.7)
  fit <- e$update_gamma_sigma(e$y,n,e$prior_g,e$prior_s,
    gamma=.7,var.gam=.01,sigma=.3,var.sig=.01,exps=e$exps,exps2=e$exps2,
    sts=e$sts,sts2=e$sts2,uts=e$uts,inv.uts=e$inv.uts,s_init=.3,g_init=.7)
  mode <- as.numeric(fit$E.theta); V <- as.matrix(fit$Hess.LD)
  objective <- function(z)e$dq_transf(z[1],z[2])
  independent_mode <- stats::optim(mode, function(z)-objective(z), method="BFGS",
                                   control=list(reltol=1e-12))$par
  independent_V <- solve(-numDeriv::hessian(objective, independent_mode))
  a <- mode - width*sqrt(diag(V)); b <- mode + width*sqrt(diag(V))
  gu <- seq(a[1],b[1],length.out=grid_n); gx<-seq(a[2],b[2],length.out=grid_n)
  # Product trapezoidal quadrature, without using the Laplace density as weight.
  # Independent sufficient-statistic expansion, vectorized over sigma. Unlike
  # calling dq_transf at every grid point, this does not reuse its formula body.
  independent_target <- function(u,x) {
    gamma <- e$gamma_from_theta(x)
    A<-e$A.fn(e$p0,gamma); B<-e$B.fn(e$p0,gamma); C<-e$C.fn(e$p0,gamma)
    err2<-e$y^2-2*e$y*e$exps+e$exps2
    inverse_term<-e$prior_s[2]+sum(e$uts)+
      (sum(e$inv.uts*err2)-2*A*sum(e$y-e$exps)+A^2*sum(e$uts))/(2*B)
    direct_term<-C^2*gamma^2*sum(e$inv.uts*e$sts2)/(2*B)
    constant<-log(e$PriorGammaDens(gamma,e$prior_g))-.5*n*log(B)+
      C*abs(gamma)*sum((e$y-e$exps)*e$sts*e$inv.uts)/B-
      C*abs(gamma)*A*sum(e$sts)/B+x-exp(x)
    -(e$prior_s[1]+1.5*n)*u-inverse_term*exp(-u)-direct_term*exp(u)+constant
  }
  probes<-rbind(mode,mode+c(.1,.1),mode-c(.1,.1))
  kernel_difference<-max(abs(apply(probes,1,function(z)
    independent_target(z[1],z[2])-objective(z))))
  ll<-vapply(gx,function(x)independent_target(gu,x),numeric(grid_n))
  anchor<-max(ll);wt<-rep(1,grid_n);wt[c(1,grid_n)]<-.5
  weights<-exp(ll-anchor)*tcrossprod(wt)
  mass<-sum(weights); weights<-weights/mass
  sigma<-exp(gu);gamma<-e$LL+(e$UU-e$LL)*exp(-exp(gx))
  means<-c(sigma=sum(weights*sigma),inv_sigma=sum(weights/sigma),
           gamma=sum(sweep(weights,2,gamma,`*`)),u=sum(weights*gu),
           x=sum(sweep(weights,2,gx,`*`)))
  log_integral<-anchor+log(mass)+log(gu[2]-gu[1])+log(gx[2]-gx[1])
  Htheta <- log(2*pi*exp(1)) + .5*as.numeric(determinant(V,logarithm=TRUE)$modulus)
  entropy_exact_gaussian <- Htheta+log(e$UU-e$LL)+sum(mode)-exp(mode[2]+V[2,2]/2)
  entropy_delta_reference <- Htheta+log(e$UU-e$LL)+sum(mode)-exp(mode[2])*(1+V[2,2]/2)
  list(fit=fit,mode=mode,covariance=V,independent_mode=independent_mode,
       independent_covariance=independent_V,quadrature=means,log_integral=log_integral,
       domain_lower=a,domain_upper=b,grid_n=grid_n,width=width,
       entropy_exact_gaussian=entropy_exact_gaussian,entropy_delta_reference=entropy_delta_reference,
       kernel_difference=kernel_difference,
       laplace_delta=c(sigma=fit$E.sigma,inv_sigma=fit$E.inv.sigma,gamma=fit$E.gam))
}
