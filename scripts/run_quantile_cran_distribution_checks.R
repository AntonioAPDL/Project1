#!/usr/bin/env Rscript
# Compile only the pinned published distribution component in an isolated scope.
# No package installation, model fitting or analysis-environment mutation.
args <- commandArgs(TRUE)
stopifnot(length(args) == 2L)
archive <- normalizePath(args[1L]); out <- args[2L]
if (file.exists(out)) stop("Use a fresh evidence directory")
dir.create(out, recursive = TRUE); out <- normalizePath(out)
expected <- "de2de1021b0160ff13ce8ec3aa09fec47274d95f9737da125a718ffc313a49b9"
stopifnot(identical(digest::digest(file = archive, algo = "sha256"), expected))
utils::untar(archive, files = "exdqlm/src/exAL.cpp", exdir = out)
component <- file.path(out, "exdqlm", "src", "exAL.cpp")
native <- new.env(parent = globalenv())
Rcpp::sourceCpp(component, env = native, cacheDir = file.path(out, "native_cache"), rebuild = TRUE)
rows <- list()
record <- function(id, status, detail, metric = NULL) {
  rows[[length(rows)+1L]] <<- list(id = id, status = status, detail = detail, metric = metric)
  jsonlite::write_json(list(scope = "isolated_published_distribution_component",
    source_archive_sha256 = expected, component_sha256 = digest::digest(file = component, algo = "sha256"),
    rows = rows), file.path(out, "evidence.json"), pretty = TRUE, auto_unbox = TRUE,
    null = "null", na = "null", digits = 16)
}
check <- function(id, condition, detail, metric = NULL) {
  record(id, if (isTRUE(condition)) "pass" else "fail", detail, metric)
}
parameters <- function(p0, gamma) {
  g <- exp(log(2) + stats::pnorm(-abs(gamma), log.p = TRUE) + gamma^2/2)
  p <- (gamma < 0) + (p0 - (gamma < 0))/g
  alpha <- if (gamma == 0) 0 else abs(gamma)/((gamma > 0)-p)
  list(p = p, alpha = alpha)
}
# Independent marginalization over the half-normal shift of an AL variable.
reference <- function(x, p0, gamma, cdf = FALSE) {
  a <- parameters(p0, gamma)
  f <- function(s) {
    r <- x - a$alpha*s
    val <- if (cdf) ifelse(r < 0, a$p*exp((1-a$p)*pmin(r, 0)),
      1-(1-a$p)*exp(-a$p*pmax(r, 0))) else
      exp(log(a$p)+log1p(-a$p)-ifelse(r >= 0, a$p*r, (a$p-1)*r))
    2*stats::dnorm(s)*val
  }
  knot <- if (a$alpha == 0) -1 else x/a$alpha
  intervals <- if (is.finite(knot) && knot > 0) c(0, knot, Inf) else c(0, Inf)
  pieces <- lapply(seq_len(length(intervals)-1L), function(j)
    stats::integrate(f, intervals[j], intervals[j+1L], rel.tol = 1e-10, abs.tol = 1e-12))
  list(value = sum(vapply(pieces, `[[`, 0, "value")), error = sum(vapply(pieces, `[[`, 0, "abs.error")))
}
for (p0 in c(.05,.20,.35,.50,.65,.80,.95)) {
  bounds <- native$get_gamma_bounds_cpp(p0)
  for (gamma in c(.15*bounds[1L], 0, .15*bounds[2L])) {
    errors <- numeric(); reference_error <- 0
    for (x in c(-1,0,1)) {
      d <- reference(x,p0,gamma); p <- reference(x,p0,gamma,TRUE)
      errors <- c(errors, abs(native$dexal_cpp(x,p0,0,1,gamma,FALSE)-d$value),
        abs(native$pexal_cpp(x,p0,0,1,gamma,TRUE,FALSE)-p$value))
      reference_error <- max(reference_error,d$error,p$error)
    }
    check(sprintf("density_cdf_p%02d_gamma_%+.6f",round(p0*100),gamma),
      max(errors) < 2e-8 && reference_error < 1e-8,
      "Published component versus independent half-normal/AL marginalization on moderate fixtures",
      list(max_absolute_error=max(errors),reference_error=reference_error))
    check(sprintf("location_quantile_p%02d_gamma_%+.6f",round(p0*100),gamma),
      abs(native$pexal_cpp(0,p0,0,1,gamma,TRUE,FALSE)-p0)<1e-9,
      "The location is the specified p0 quantile; this is not interval calibration")
  }
}
set.seed(20261206); a <- native$rexal_cpp(64,.5,0,1,.2)
set.seed(20261206); b <- native$rexal_cpp(64,.5,0,1,.2); c <- native$rexal_cpp(64,.5,0,1,.2)
check("rng_replay_and_advance",identical(a,b)&&!identical(b,c),"R-seeded observation draws replay and then advance")
set.seed(20261206); n <- 10000L; p0 <- .5; gamma <- .2; a <- parameters(p0,gamma)
samples <- native$rexal_cpp(n,p0,0,1,gamma)
mean_ref <- (1-2*a$p)/(a$p*(1-a$p))+a$alpha*sqrt(2/pi)
variance_ref <- (1-2*a$p+2*a$p^2)/(a$p^2*(1-a$p)^2)+a$alpha^2*(1-2/pi)
check("observation_draw_mean",abs(mean(samples)-mean_ref)<6*sqrt(variance_ref/n),
  "Analytic observation mean within a predeclared six-standard-error Monte Carlo tolerance",
  list(sample_mean=mean(samples),reference_mean=mean_ref,standard_error=sqrt(variance_ref/n)))
# Known published limitations are measured, not silently called passing APIs.
log_error <- try(native$qexal_cpp(log(.5),.5,0,1,.2,TRUE,TRUE),silent=TRUE)
record("published_log_probability_limitation","measured",
  "The published quantile component rejects a valid log probability before conversion",
  list(valid_log_input=log(.5),rejected=inherits(log_error,"try-error")))
lower <- native$pexal_cpp(-5,.5,0,1,.2,TRUE,FALSE)
upper <- native$pexal_cpp(5,.5,0,1,.2,TRUE,FALSE)
record("published_fixed_quantile_bracket","measured",
  "Probabilities beyond the endpoint CDF values cannot be solved by the fixed mu +/- 5*sigma bracket",
  list(bracket_cdf=c(lower,upper),example_probability=.99999,example_is_outside=.99999>upper))
raw <- native$dexal_cpp(1e6,.5,0,1,0,TRUE)
record("published_log_density_underflow","measured",
  "Taking log after the ordinary-scale AL density underflows although the exact log density is finite",
  list(package_log_density=raw,exact_log_density=log(.25)-.5e6))
if (any(vapply(rows,function(r)identical(r$status,"fail"),FALSE))) quit(status=1L)
