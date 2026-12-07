# Independent mathematical references for the isolated quantile audit.
# This file has no top-level numerical work, data access, fitting or compilation.
# Production functions are obtained from explicit lexical owners: top-level
# helper files, or direct assignments in objective_deltas' body. A restricted
# owner closure creates its real child closures in one controlled frame. Targets
# inside update_gamma_sigma retain that additional enclosing frame as well.

qm3_probabilities <- c(.05, .20, .35, .50, .65, .80, .95)
qm3_routes <- c(U = "OptimalModelSLexAL.r", drop = "DISC_Optimal_Synth_Ranges_W.r",
                keep = "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")

qm3_assignment <- function(x, name = NULL) {
  ok <- is.call(x) && length(x) == 3L && is.symbol(x[[1L]]) &&
    as.character(x[[1L]]) %in% c("<-", "=") && is.symbol(x[[2L]])
  ok && (is.null(name) || identical(as.character(x[[2L]]), name))
}

qm3_top_function <- function(path, name, envir, occurrence = "last") {
  tree <- parse(path, keep.source = TRUE)
  hit <- which(vapply(as.list(tree), function(x) {
    qm3_assignment(x, name) && is.call(x[[3L]]) &&
      identical(x[[3L]][[1L]], as.name("function"))
  }, logical(1)))
  if (!length(hit)) stop("No top-level function assignment: ", name, " in ", path)
  k <- if (identical(occurrence, "last")) tail(hit, 1L) else hit[[as.integer(occurrence)]]
  eval(tree[[k]], envir)
  fn <- get(name, envir, inherits = FALSE)
  attr(fn, "audit_top_level_index") <- k
  assign(name, fn, envir)
  fn
}

qm3_contains_assignment <- function(x, name) {
  if (!(is.call(x) || is.expression(x) || is.pairlist(x))) return(FALSE)
  if (qm3_assignment(x, name)) return(TRUE)
  any(vapply(as.list(x), function(z) {
    if (identical(z, quote(expr = ))) FALSE else qm3_contains_assignment(z, name)
  }, logical(1)))
}

qm3_base_environment <- function() {
  e <- new.env(parent = baseenv())
  # Explicit whitelist; no lookup in globalenv() or an attached-package search path.
  for (n in c("optim", "optimize", "plogis", "qlogis", "pnorm", "qnorm",
              "dnorm", "pt", "dt", "integrate", "uniroot"))
    assign(n, getExportedValue("stats", n), e)
  e$head <- utils::head; e$tail <- utils::tail
  e$UNIV_AL_MODE <- FALSE; e$DISC_W_AL_MODE <- FALSE
  flags <- list(OBJECTIVE_GUARD_ENABLED = TRUE, OBJECTIVE_GUARD_FAIL_FAST = FALSE,
    OBJECTIVE_GUARD_LOG_FAILURES = FALSE, OBJECTIVE_GUARD_MODE = "penalty",
    OBJECTIVE_GUARD_PENALTY = 1e12, THETA_SIGMA_LOWER = log(1e-4),
    THETA_SIGMA_UPPER = log(1e3), THETA_GAMMA_LOWER = stats::qlogis(1e-6),
    THETA_GAMMA_UPPER = stats::qlogis(1 - 1e-6), HESSIAN_RIDGE_INIT = 1e-6,
    HESSIAN_RIDGE_MULTIPLIER = 10, HESSIAN_RIDGE_MAX_TRIES = 8L,
    MEDIAN_SIGMA_ONLY_FALLBACK_ENABLED = FALSE, MEDIAN_SIGMA_ONLY_FALLBACK_TOL = 1e-8,
    MEDIAN_STEP_DAMPING_ENABLED = FALSE, MEDIAN_STATE_GUARD_SIGMA_ONLY_ENABLED = FALSE,
    MEDIAN_STATE_GUARD_SIGMA_ONLY_ANCHOR = "zero",
    MEDIAN_MAX_ABS_GAMMA_STEP = .25, MEDIAN_MAX_ABS_LOG_SIGMA_STEP = .5,
    LAPLACE_SPLIT_NEAR_ZERO_ENABLED = FALSE, LAPLACE_SPLIT_NEAR_ZERO_ABS_GAMMA = .05,
    LAPLACE_SPLIT_NEAR_ZERO_REL_SUPPORT = .02, LAPLACE_SPLIT_ZERO_MARGIN_ABS_GAMMA = 1e-6,
    LAPLACE_SPLIT_ON_GUARD = FALSE, NEAR_ZERO_FALLBACK_ENABLED = FALSE,
    NEAR_ZERO_FALLBACK_MODE = "off", NEAR_ZERO_GAMMA_ANCHOR = "full_candidate",
    COHERENCE_GUARD_ENABLED = TRUE, COHERENCE_MIN_UTS_PSI = 1e-8,
    COHERENCE_NONNEGATIVE_TOL = 1e-10)
  for (n in names(flags)) assign(paste0("DISC_GAMSIG_", n), flags[[n]], e)
  if (requireNamespace("numDeriv", quietly = TRUE)) e$hessian <- numDeriv::hessian
  if (requireNamespace("expint", quietly = TRUE)) e$expint_E1 <- expint::expint_E1
  e
}

qm3_route_environment <- function(repo, route, full_update = FALSE) {
  base <- qm3_base_environment()
  path <- file.path(repo, qm3_routes[[route]])
  needed <- c("log.g", "L.fn", "U.fn", "p.fn", "A.fn", "B.fn", "C.fn",
              "update_sts", "update_uts", "gig_entrop", "PriorGammaDens", "Kprime_over_K_half")
  needed <- c(needed, if (route == "keep")
    c("disc_w_safe_mills_pos", "disc_w_pos_truncnorm_moments") else "Kprime")
  if (full_update) needed <- c(needed, "update_gamma_sigma")
  # These three scripts place the audited definitions directly inside the
  # top-level objective_deltas function. Evaluate a restricted copy of that
  # explicit owner, never a recursive search that hoists arbitrary occurrences.
  owner <- qm3_top_function(path,"objective_deltas",base)
  parts <- as.list(body(owner))[-1L]
  chosen <- integer()
  lexical_indices <- setNames(integer(length(needed)),needed)
  for (n in needed) {
    hit <- which(vapply(parts,function(x) qm3_assignment(x,n) && is.call(x[[3L]]) &&
      identical(x[[3L]][[1L]],as.name("function")),logical(1)))
    if(length(hit)!=1L)stop("Expected one direct objective_deltas/",n," definition; found ",length(hit))
    chosen <- c(chosen,hit);lexical_indices[[n]]<-hit
  }
  factory <- owner
  body(factory) <- as.call(c(list(as.name("{")),parts[sort(chosen)],list(quote(environment()))))
  e <- factory()
  if(!identical(parent.env(e),base))stop("Unexpected owner-frame ancestry")
  for(n in needed) {
    fn<-get(n,e,inherits=FALSE)
    if(!identical(environment(fn),e))stop("Lost lexical closure for ",n)
    attr(fn,"audit_lexical_scope")<-paste0("objective_deltas/body[",lexical_indices[[n]],"]")
    assign(n,fn,e)
  }
  helper <- file.path(repo, "R/disc_w/10_gamsig_laplace.R")
  tree <- parse(helper, keep.source = FALSE)
  for (x in as.list(tree)) if (qm3_assignment(x) && is.call(x[[3L]]) &&
      identical(x[[3L]][[1L]], as.name("function"))) eval(x, e)
  attr(e, "source_file") <- path
  attr(e, "source_md5") <- unname(tools::md5sum(path))
  attr(e, "lexical_owner") <- "top-level objective_deltas; selected direct function assignments only"
  attr(e, "lexical_indices") <- lexical_indices
  e
}

# A restricted enclosing closure evaluates the original target-definition branch
# and returns that function. This executes no optimizer or fit-loop statements.
qm3_capture_target <- function(update, args, route) {
  parts <- as.list(body(update))[-1L]
  selected <- if (route == "U") {
    ii <- which(vapply(parts, function(x) qm3_assignment(x, "gamma_from_theta") ||
      qm3_assignment(x, "dq_transf"), logical(1)))
    if (length(ii) != 2L) stop("Unexpected U target lexical scope")
    parts[ii]
  } else {
    ii <- which(vapply(parts, function(x) is.call(x) &&
      identical(x[[1L]], as.name("if")) &&
      qm3_contains_assignment(x, "dq_transf"), logical(1)))
    if (length(ii) != 1L) stop("Unexpected M target branch scope")
    parts[ii]
  }
  captured <- update
  body(captured) <- as.call(c(list(as.name("{")), selected, list(as.name("dq_transf"))))
  ans <- do.call(captured, args)
  if (!is.function(ans) || identical(environment(ans), globalenv()))
    stop("Target closure capture failed")
  attr(ans, "capture_scope") <- if (route == "U")
    "update_gamma_sigma/{gamma_from_theta,dq_transf}" else
    "update_gamma_sigma/if(!Climate_Center)/selected branch"
  ans
}

qm3_logdiff <- function(a, b) {
  if (!is.finite(b)) return(a)
  if (b > a) stop("Invalid log difference")
  a + log(-expm1(b - a))
}

qm3_log_normal_interval <- function(a, b) {
  if (b <= a) return(-Inf)
  if (a >= 0) qm3_logdiff(stats::pnorm(a, lower.tail = FALSE, log.p = TRUE),
                        stats::pnorm(b, lower.tail = FALSE, log.p = TRUE)) else
    qm3_logdiff(stats::pnorm(b, log.p = TRUE), stats::pnorm(a, log.p = TRUE))
}

qm3_logsum <- function(x) {
  m <- max(x)
  if (!is.finite(m)) return(m)
  m + log(sum(exp(x - m)))
}

qm3_map <- function(p0, gamma) {
  gamma <- as.numeric(gamma)
  logg <- log(2) + stats::pnorm(-abs(gamma), log.p = TRUE) + gamma^2 / 2
  p <- ifelse(gamma < 0, 1 + (p0 - 1) * exp(-logg), p0 * exp(-logg))
  list(p = p, A = (1 - 2 * p) / (p * (1 - p)), B = 2 / (p * (1 - p)),
       C = 1 / (as.numeric(gamma > 0) - p), k = abs(gamma) / (as.numeric(gamma > 0) - p))
}

qm3_support <- function(p0) {
  g <- function(x) exp(log(2) + stats::pnorm(-abs(x), log.p = TRUE) + x*x/2)
  c(L = stats::uniroot(function(x) g(x) - (1 - p0), c(-1000, 0), tol = 1e-12)$root,
    U = stats::uniroot(function(x) g(x) - p0, c(0, 1000), tol = 1e-12)$root)
}

qm3_check_loss <- function(x, p) x * (p - as.numeric(x < 0))
qm3_al_density <- function(x, p, sigma = 1) p * (1 - p) / sigma *
  exp(-qm3_check_loss(x / sigma, p))
qm3_al_cdf <- function(x, p, sigma = 1) ifelse(x < 0,
  p * exp((1 - p) * pmin(x, 0) / sigma),
  1 - (1 - p) * exp(-p * pmax(x, 0) / sigma))

# Closed marginal density from AL + signed-half-normal convolution. This is
# independent of the production rexal/dexal implementation and augmented target.
qm3_exal_density <- function(y, p0, gamma, sigma = 1, eta = 0, log = FALSE) {
  z <- qm3_map(p0, gamma); p <- z$p; k <- z$k
  half_mgf <- function(t, lo, hi) log(2) + t*t/2 +
    qm3_log_normal_interval(lo - t, hi - t)
  out <- vapply((y - eta) / sigma, function(x) {
    if (gamma == 0) return(log(p * (1 - p)) - log(sigma) - qm3_check_loss(x, p))
    if (k > 0 && x <= 0)
      h <- (1 - p) * x + half_mgf(-(1 - p) * k, 0, Inf)
    else if (k > 0) {
      cut <- x / k
      h <- qm3_logsum(c(-p*x + half_mgf(p*k, 0, cut),
        (1-p)*x + half_mgf(-(1-p)*k, cut, Inf)))
    } else if (x >= 0) h <- -p*x + half_mgf(p*k, 0, Inf)
    else {
      cut <- x / k
      h <- qm3_logsum(c((1-p)*x + half_mgf(-(1-p)*k, 0, cut),
        -p*x + half_mgf(p*k, cut, Inf)))
    }
    log(p * (1 - p)) - log(sigma) + h
  }, numeric(1))
  if (log) out else exp(out)
}

qm3_exal_cdf <- function(y, p0, gamma, sigma = 1, eta = 0, tol = 1e-10) {
  z <- qm3_map(p0, gamma)
  stats::integrate(function(s) 2 * stats::dnorm(s) *
    qm3_al_cdf(y - eta - sigma*z$k*s, z$p, sigma), 0, Inf,
    rel.tol = tol, abs.tol = tol / 10, subdivisions = 300L)
}

qm3_normal_exp_density <- function(y, p0, gamma, sigma, s, representation = "z") {
  z <- qm3_map(p0, gamma)
  # Jacobian in the log mixing coordinate is included explicitly.
  stats::integrate(function(t) {
    v <- exp(t)
    if (representation == "v") {
      mu <- sigma*z$k*s + z$A*v
      variance <- sigma*z$B*v
      exp(stats::dnorm(y, mu, sqrt(variance), log = TRUE) - v/sigma - log(sigma) + t)
    } else {
      mu <- sigma*z$k*s + sigma*z$A*v
      variance <- sigma^2*z$B*v
      exp(stats::dnorm(y, mu, sqrt(variance), log = TRUE) - v + t)
    }
  }, -45, 9 + max(0, log(sigma)), rel.tol = 1e-10, abs.tol = 1e-12,
  subdivisions = 350L)
}

qm3_gig_integrals <- function(lambda, chi, psi, tol = 1e-10, extra = 0) {
  if (chi <= 0 || psi <= 0) stop("GIG integral requires positive chi and psi")
  d <- sqrt(lambda^2 + chi * psi)
  mode <- log(if (lambda >= 0) (lambda + d) / psi else chi / (d - lambda))
  lk <- function(t) lambda*t - (chi*exp(-t) + psi*exp(t))/2
  anchor <- lk(mode)
  lo <- mode - 2; hi <- mode + 2
  while (lk(lo) - anchor + abs(lo - mode) > -50 && lo > mode - 100) lo <- lo - 2
  while (lk(hi) - anchor + abs(hi - mode) > -50 && hi < mode + 100) hi <- hi + 2
  lo <- lo - extra; hi <- hi + extra
  integ <- function(f) stats::integrate(function(t) f(t) * exp(lk(t) - anchor),
    lo, hi, rel.tol = tol, abs.tol = tol / 10, subdivisions = 500L)
  den <- integ(function(t) rep(1, length(t)))
  logZ <- log(den$value) + anchor
  first <- integ(exp); inverse <- integ(function(t) exp(-t)); elog <- integ(identity)
  entropy <- integ(function(t) -((lambda - 1)*t -
    (chi*exp(-t) + psi*exp(t))/2 - logZ))
  list(mean = first$value/den$value, inverse = inverse$value/den$value,
       log = elog$value/den$value, entropy = entropy$value/den$value,
       log_normalizer = logZ, lower = lo, upper = hi,
       reference_error = max(den$abs.error, first$abs.error, inverse$abs.error,
         elog$abs.error, entropy$abs.error) / den$value)
}

qm3_tn_integrals <- function(mu, variance, tol = 1e-10) {
  sd <- sqrt(variance); logZ <- stats::pnorm(mu/sd, log.p = TRUE)
  ld <- function(x) stats::dnorm(x, mu, sd, log = TRUE) - logZ
  int <- function(f) stats::integrate(function(x) {
    l <- ld(x); v <- f(x, l) * exp(l); v[!is.finite(v) & exp(l) == 0] <- 0; v
  }, 0, Inf, rel.tol = tol, abs.tol = tol / 10, subdivisions = 500L)
  a <- int(function(x,l) rep(1, length(x))); b <- int(function(x,l) x)
  c <- int(function(x,l) x*x); d <- int(function(x,l) -l)
  list(mass = a$value, mean = b$value, second = c$value, entropy = d$value,
       reference_error = max(a$abs.error,b$abs.error,c$abs.error,d$abs.error))
}

qm3_tn_moments <- function(mu, variance) {
  sd <- sqrt(variance); z <- mu/sd
  r <- exp(stats::dnorm(z, log = TRUE) - stats::pnorm(z, log.p = TRUE))
  list(mean = mu + sd*r, second = variance + mu^2 + mu*sd*r)
}

qm3_legendre <- local({
  cache <- new.env(parent = emptyenv())
  function(n, lo = -1, hi = 1) {
    key <- as.character(n)
    if (!exists(key, cache, inherits = FALSE)) {
      j <- seq_len(n - 1L); b <- j / sqrt(4*j*j - 1)
      J <- matrix(0, n, n); J[cbind(j,j+1L)] <- b; J[cbind(j+1L,j)] <- b
      e <- eigen(J, symmetric = TRUE)
      o <- order(e$values)
      assign(key, list(x = e$values[o], w = 2*e$vectors[1L,o]^2), cache)
    }
    q <- get(key, cache, inherits = FALSE)
    list(x = lo + (hi-lo)*(q$x+1)/2, w = q$w*(hi-lo)/2)
  }
})

qm3_gamma_transform <- function(x, support, route, clamp = FALSE) {
  support <- as.numeric(support)
  v <- if (route == "U") exp(-exp(x)) else stats::plogis(x)
  if (clamp) v <- pmin(pmax(v, 1e-12), 1-1e-12)
  support[1] + diff(support)*v
}
qm3_gamma_inverse <- function(g, support, route) {
  support <- as.numeric(support); g <- as.numeric(g)
  p <- (g-support[1])/diff(support)
  if (route == "U") log(-log(p)) else stats::qlogis(p)
}
qm3_log_jacobian <- function(u, x, support, route, omit_width = FALSE) {
  if (route == "U") {
    u + x - exp(x) + if (omit_width) 0 else log(diff(support))
  } else {
    u + log(diff(support)) + stats::plogis(x, log.p = TRUE) +
      stats::plogis(x, lower.tail = FALSE, log.p = TRUE)
  }
}

qm3_coef_names <- c("sigma", "inv_sigma", "gamma", "a", "b", "c", "d", "e", "f")
qm3_coefficient_point <- function(sigma, gamma, p0) {
  sigma <- as.numeric(sigma); gamma <- as.numeric(gamma)
  z <- qm3_map(p0,gamma)
  c(sigma=sigma,inv_sigma=1/sigma,gamma=gamma,a=1/(sigma*z$B),
    b=z$A/(sigma*z$B),c=z$A^2/(sigma*z$B),d=z$k/z$B,
    e=z$A*z$k/z$B,f=sigma*z$k^2/z$B)
}

qm3_gaussian_tilt <- function(mu, V, p0, support, route, n = 100L, width = 11) {
  mu <- as.numeric(mu)
  expectation <- function(k, f) {
    m <- mu[2] + k*V[1,2]; sd <- sqrt(V[2,2])
    lo <- m-width*sd; hi <- m+width*sd
    cut <- qm3_gamma_inverse(0,support,route)
    edges <- sort(unique(c(lo,cut[cut>lo & cut<hi],hi)))
    value <- sum(vapply(seq_len(length(edges)-1L),function(i) {
      q <- qm3_legendre(n,edges[i],edges[i+1L])
      g <- qm3_gamma_transform(q$x,support,route)
      sum(q$w*stats::dnorm(q$x,m,sd)*f(g))
    },0))
    exp(k*mu[1]+k*k*V[1,1]/2) * value
  }
  coeff <- function(g, n) vapply(g,function(z) qm3_coefficient_point(1,z,p0)[[n]],numeric(1))
  c(sigma=exp(mu[1]+V[1,1]/2),inv_sigma=exp(-mu[1]+V[1,1]/2),
    gamma=expectation(0,identity),a=expectation(-1,function(g)coeff(g,"a")),
    b=expectation(-1,function(g)coeff(g,"b")),c=expectation(-1,function(g)coeff(g,"c")),
    d=expectation(0,function(g)coeff(g,"d")),e=expectation(0,function(g)coeff(g,"e")),
    f=expectation(1,function(g)coeff(g,"f")))
}

qm3_gaussian_tensor <- function(mu,V,p0,support,route,n=65L,width=10) {
  mu <- as.numeric(mu)
  q <- qm3_legendre(n,-width,width)
  L <- t(chol(V));xi0 <- qm3_gamma_inverse(0,support,route)
  outer_value <- vapply(q$x,function(z1) {
    cut <- (xi0-mu[2]-L[2,1]*z1)/L[2,2]
    edges <- sort(unique(c(-width,cut[cut> -width & cut<width],width)))
    parts <- vapply(seq_len(length(edges)-1L),function(j) {
      r <- qm3_legendre(n,edges[j],edges[j+1L])
      u <- mu[1]+L[1,1]*z1
      gam <- qm3_gamma_transform(mu[2]+L[2,1]*z1+L[2,2]*r$x,support,route)
      val <- vapply(gam,function(g)qm3_coefficient_point(exp(u),g,p0),numeric(9))
      as.numeric(val %*% (r$w*stats::dnorm(r$x)))
    },numeric(9))
    rowSums(parts)
  },numeric(9))
  setNames(as.numeric(outer_value %*% (q$w*stats::dnorm(q$x))),qm3_coef_names)
}

qm3_gram <- function(v) matrix(c(v["a"],v["b"],v["d"],v["b"],v["c"],v["e"],
                               v["d"],v["e"],v["f"]),3,3)

qm3_prior_gamma_log <- function(gamma, prior, support) {
  a <- (support[1]-prior[1])/prior[2]; b <- (support[2]-prior[1])/prior[2]
  logZ <- if (a >= 0) qm3_logdiff(stats::pt(a,prior[3],lower.tail=FALSE,log.p=TRUE),
    stats::pt(b,prior[3],lower.tail=FALSE,log.p=TRUE)) else
    qm3_logdiff(stats::pt(b,prior[3],log.p=TRUE),stats::pt(a,prior[3],log.p=TRUE))
  stats::dt((gamma-prior[1])/prior[2],prior[3],log=TRUE)-log(prior[2])-logZ
}

qm3_frozen_fixture <- function(p0=.2, forecast=FALSE) {
  support <- qm3_support(p0); g <- unname(if(p0<=.5) .32*support[2] else .32*support[1])
  n <- 12L; eta <- .2*sin(seq_len(n)/3); var <- rep(.015,n)
  z <- qm3_map(p0,g); y <- eta + z$A*.3 + z$k*.3*.7 + .25*cos(seq_len(n)*1.7)
  out <- list(y=y,eta=eta,eta2=eta^2+var,s=rep(.7,n),s2=rep(.65,n),
              v=rep(.3,n),iv=rep(4,n),p0=p0,g=g,sigma=.3,
              prior_g=c(g,.065*diff(support),8),prior_s=c(12,3.3),support=support)
  if(forecast) {
    out$forecast <- list(y=matrix(c(.25,.8,.45,1.05),2,2),eta=c(.2,.4),
      eta2=c(.2,.4)^2+c(.03,.04),s=c(.5,.8,.65,.9),s2=c(.4,.85,.6,1.05),
      v=c(.3,.5,.4,.6),iv=c(4,2.5,3,2))
  }
  out
}

qm3_flatten_fixture <- function(f) {
  if(is.null(f$forecast)) return(f)
  a<-f$forecast
  for(n in c("y","s","s2","v","iv"))f[[n]]<-c(f[[n]],as.numeric(a[[n]]))
  f$eta<-c(f$eta,rep(a$eta,ncol(a$y)))
  f$eta2<-c(f$eta2,rep(a$eta2,ncol(a$y)))
  f$forecast<-NULL;f
}

qm3_update_args <- function(f, route, missing_variance=FALSE) {
  out <- list(y=f$y,nn=length(f$y),prior_g=f$prior_g,prior_s=f$prior_s,
    gamma=f$g,var.gam=.01,sigma=f$sigma,var.sig=if(missing_variance)NULL else .01,
    exps=f$eta,exps2=f$eta2,sts=f$s,sts2=f$s2,uts=f$v,inv.uts=f$iv,
    s_init=f$sigma,g_init=f$g)
  if(route!="U") {
    out$Climate_Center<-!is.null(f$forecast)
    if(!is.null(f$forecast)) {
      a<-f$forecast;out$ensembles_j<-a$y;out$num_mem_j<-ncol(a$y);out$k_forecast<-nrow(a$y)
      out$exps<-c(f$eta,a$eta);out$exps2<-c(f$eta2,a$eta2)
      out$sts_f<-a$s;out$sts2_f<-a$s2;out$uts_f<-a$v;out$inv.uts_f<-a$iv
    }
  }
  out
}

qm3_frozen_stats <- function(f,gamma) {
  f<-qm3_flatten_fixture(f);z<-qm3_map(f$p0,gamma);r<-f$y-f$eta
  r2<-f$y^2-2*f$y*f$eta+f$eta2;N<-length(r)
  list(alpha=f$prior_s[1]+1.5*N,
    beta=f$prior_s[2]+sum(f$v)+(sum(r2*f$iv)-2*z$A*sum(r)+z$A^2*sum(f$v))/(2*z$B),
    delta=z$k^2*sum(f$s2*f$iv)/(2*z$B),
    h=z$k*(sum(r*f$s*f$iv)-z$A*sum(f$s))/z$B,B=z$B,N=N)
}

qm3_frozen_target <- function(u,x,f,support,route) {
  g<-qm3_gamma_transform(x,support,route);s<-qm3_frozen_stats(f,g)
  qm3_prior_gamma_log(g,f$prior_g,f$support)-s$N/2*log(s$B)+s$h-
    (s$alpha+1)*u-s$beta*exp(-u)-s$delta*exp(u)+
    qm3_log_jacobian(u,x,support,route,omit_width=route=="U")
}

qm3_gig_log_normalizer <- function(k,chi,psi) {
  if(psi==0) {
    if(k>=0)stop("Improper zero-psi GIG kernel")
    return(lgamma(-k)+k*log(chi/2))
  }
  z<-sqrt(chi*psi);b<-besselK(z,abs(k),expon.scaled=TRUE)
  if(is.finite(b)&&b>0)return(log(2)+.5*k*log(chi/psi)+log(b)-z)
  qm3_gig_integrals(k,chi,psi)$log_normalizer
}

qm3_collapsed_reference <- function(f,support,n=100L) {
  bounds<-sort(unique(c(support,0)));bounds<-bounds[bounds>=support[1]&bounds<=support[2]]
  q<-lapply(seq_len(length(bounds)-1L),function(i)qm3_legendre(n,bounds[i],bounds[i+1]))
  gam<-unlist(lapply(q,`[[`,"x"));w<-unlist(lapply(q,`[[`,"w"))
  tab<-vapply(gam,function(g){
    s<-qm3_frozen_stats(f,g)
    if(s$beta<=0||s$delta<0)stop("Incoherent frozen-factor kernel")
    k<--s$alpha;chi<-2*s$beta;psi<-2*s$delta
    z<-qm3_gig_log_normalizer(k,chi,psi)
    es<-exp(qm3_gig_log_normalizer(k+1,chi,psi)-z)
    ei<-exp(qm3_gig_log_normalizer(k-1,chi,psi)-z)
    c(logw=qm3_prior_gamma_log(g,f$prior_g,f$support)-s$N/2*log(s$B)+s$h+z,
      sigma=es,inv_sigma=ei,gamma=g)
  },numeric(4))
  anchor<-max(tab[1,]);weights<-w*exp(tab[1,]-anchor);mass<-sum(weights)
  list(moments=setNames(as.numeric(tab[-1,,drop=FALSE]%*%weights/mass),
                       c("sigma","inv_sigma","gamma")),
       log_kernel_integral=anchor+log(mass),nodes=length(gam),support=unname(support))
}

qm3_fd_hessian <- function(f,x,step=1e-4) {
  n<-length(x);H<-matrix(0,n,n);h<-step*pmax(1,abs(x));f0<-f(x)
  for(i in seq_len(n)) {
    ei<-rep(0,n);ei[i]<-h[i];H[i,i]<-(f(x+ei)-2*f0+f(x-ei))/h[i]^2
    if(i<n)for(j in seq.int(i+1L,n)) {
      ej<-rep(0,n);ej[j]<-h[j]
      H[i,j]<-(f(x+ei+ej)-f(x+ei-ej)-f(x-ei+ej)+f(x-ei-ej))/(4*h[i]*h[j]);H[j,i]<-H[i,j]
    }
  }
  H
}

# Scalar joint-posterior references are deliberately reduced models, not native
# dynamic-route fits. No production filter/update is used in these functions.
qm3_scalar_posterior <- function(loglik,m0=0,V0=1.2,cuts=numeric(),tol=1e-10) {
  lo<-m0-12*sqrt(V0);hi<-m0+12*sqrt(V0)
  lk<-function(t)stats::dnorm(t,m0,sqrt(V0),log=TRUE)+vapply(t,loglik,numeric(1))
  o<-stats::optimize(function(t)-lk(t),c(lo,hi));anchor<--o$objective
  breaks<-sort(unique(c(lo,cuts[cuts>lo&cuts<hi],hi)))
  integrate_f<-function(f,upper=hi) {
    bs<-sort(unique(c(breaks[breaks<upper],min(hi,upper))))
    if(length(bs)<2L)return(list(value=0,error=0))
    ans<-lapply(seq_len(length(bs)-1L),function(i)stats::integrate(function(t)
      f(t)*exp(lk(t)-anchor),bs[i],bs[i+1],rel.tol=tol,abs.tol=tol/10,subdivisions=400L))
    list(value=sum(vapply(ans,`[[`,0,"value")),error=sum(vapply(ans,`[[`,0,"abs.error")))
  }
  den<-integrate_f(function(t)rep(1,length(t)))
  errors<-new.env(parent=emptyenv());errors$values<-list(normalizer_relative=den$error/den$value)
  record_error<-function(label,num) {
    estimate<-num$error/den$value+abs(num$value)*den$error/den$value^2
    previous<-errors$values[[label]]
    errors$values[[label]]<-if(is.null(previous))estimate else max(previous,estimate)
    estimate
  }
  ex<-function(f,label="other_expectation") {
    num<-integrate_f(f);record_error(label,num);num$value/den$value
  }
  mean<-ex(identity,"theta_mean");second<-ex(function(t)t*t,"theta_second_moment")
  errors$values$theta_variance<-errors$values$theta_second_moment+
    2*abs(mean)*errors$values$theta_mean+errors$values$theta_mean^2
  q<-vapply(c(.025,.5,.975),function(p)stats::uniroot(function(t) {
    num<-integrate_f(function(x)rep(1,length(x)),t)
    record_error(paste0("theta_quantile_CDF_",p),num)
    num$value/den$value-p
  },c(lo,hi),tol=1e-8)$root,0)
  list(mean=mean,variance=second-mean^2,quantiles=q,
       expectation=ex,log_kernel_integral=anchor+log(den$value),
       reference_error=max(unlist(errors$values)),reference_errors=function()errors$values,
       quantile_root_tolerance=1e-8,lower=lo,upper=hi,
       prior_tail_mass=2*stats::pnorm(-12))
}

qm3_al_joint_reference <- function(y,p,a0=3,b0=1.2,m0=0,V0=1.2,tol=1e-10) {
  beta<-function(t)b0+vapply(t,function(z)sum(qm3_check_loss(y-z,p)),0)
  shape<-a0+length(y)
  ref<-qm3_scalar_posterior(function(t)-shape*log(beta(t)),m0,V0,cuts=y,tol=tol)
  ref$sigma_mean<-ref$expectation(function(t)beta(t)/(shape-1),"sigma_mean")
  ref$inv_sigma_mean<-ref$expectation(function(t)shape/beta(t),"inv_sigma_mean")
  ref$predictive_cdf<-function(x)ref$expectation(function(t){
    b<-beta(t);r<-x-t
    ifelse(r<0,p*(b/(b+(1-p)*pmax(-r,0)))^shape,
      1-(1-p)*(b/(b+p*pmax(r,0)))^shape)
  },paste0("predictive_CDF_",format(x,digits=8)))
  ref$posterior_tail_bound<-2*stats::pnorm(-12)*b0^(-shape)*exp(-ref$log_kernel_integral)
  ref
}

qm3_al_cavi <- function(y,p,a0=3,b0=1.2,m0=0,V0=1.2,start=0,tol=1e-10,maxit=2000L) {
  A<-(1-2*p)/(p*(1-p));B<-2/(p*(1-p));n<-length(y)
  m<-start;V<-V0;ev<-rep(.5,n);iv<-rep(3,n);a<-a0+1.5*n;b<-b0+n*.5
  residual<-Inf
  for(iter in seq_len(maxit)) {
    old<-c(m,V,ev,iv,a/b);is<-a/b
    V<-1/(1/V0+is*sum(iv)/B);m<-V*(m0/V0+is*sum(y*iv-A)/B)
    r2<-(y-m)^2+V;chi<-is*r2/B;psi<-is*(2+A*A/B)
    ev<-sqrt(chi/psi)+1/psi;iv<-sqrt(psi/chi)
    b<-b0+sum(ev)+(sum(iv*r2)-2*A*sum(y-m)+A*A*sum(ev))/(2*B)
    now<-c(m,V,ev,iv,a/b);residual<-max(abs(now-old)/(1+abs(old)))
    if(residual<tol)break
  }
  predictive_integral<-function(x,tol=1e-10)stats::integrate(function(t){
         r<-x-t;f<-ifelse(r<0,p*(b/(b+(1-p)*pmax(-r,0)))^a,
          1-(1-p)*(b/(b+p*pmax(r,0)))^a)
         f*stats::dnorm(t,m,sqrt(V))
       },m-11*sqrt(V),m+11*sqrt(V),rel.tol=tol,abs.tol=tol/10)
  list(mean=m,variance=V,sigma_mean=b/(a-1),inv_sigma_mean=a/b,
       shape=a,scale=b,iterations=iter,residual=residual,
       converged=residual<tol,start=start,ev=ev,iv=iv,
       predictive_cdf=function(x)predictive_integral(x)$value,
       predictive_cdf_integral=predictive_integral)
}

qm3_exal_cavi_fixed <- function(y,p0,sigma,gamma,m0=0,V0=1.2,start=0,
                                tol=1e-10,maxit=2000L) {
  z<-qm3_map(p0,gamma);a<-1/(sigma*z$B);b<-z$A/(sigma*z$B)
  c<-z$A*z$A/(sigma*z$B);d<-z$k/z$B;e<-z$A*z$k/z$B;f<-sigma*z$k*z$k/z$B
  n<-length(y);m<-start;V<-V0;es<-rep(sqrt(2/pi),n);es2<-rep(1,n)
  ev<-rep(.5,n);iv<-rep(3,n);residual<-Inf
  for(iter in seq_len(maxit)) {
    old<-c(m,V,es,es2,ev,iv)
    V<-1/(1/V0+a*sum(iv));m<-V*(m0/V0+sum(y*a*iv-d*es*iv-b))
    sv<-1/(1+f*iv);sm<-sv*(d*(y-m)*iv-e);tn<-qm3_tn_moments(sm,sv)
    es<-tn$mean;es2<-tn$second
    chi<-a*((y-m)^2+V)-2*d*es*(y-m)+f*es2;psi<-c+2/sigma
    if(any(chi<=0))stop("Nonpositive exact-CAVI chi")
    ev<-sqrt(chi/psi)+1/psi;iv<-sqrt(psi/chi)
    now<-c(m,V,es,es2,ev,iv);residual<-max(abs(now-old)/(1+abs(old)))
    if(residual<tol)break
  }
  list(mean=m,variance=V,iterations=iter,residual=residual,converged=residual<tol,
       start=start,es=es,es2=es2,ev=ev,iv=iv)
}
