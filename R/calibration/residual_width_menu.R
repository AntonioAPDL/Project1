# Proposed residual-width priors only; no fitting defaults are changed.
# IG(a,b) means b / Gamma(a, rate=1). Width is a conditional likelihood IQR,
# not the IQR of a mixture over parameters or a predictive interval.
rwm_parameters <- function(width, family, p0 = .5, route = "M") {
  stopifnot(length(width) == 1L, is.finite(width), width > 0,
    family %in% c("N", "AL", "exAL"), route %in% c("U", "M"),
    length(p0) == 1L, p0 > 0, p0 < 1)
  unit <- if (family == "N") diff(stats::qnorm(c(.25, .75))) else cpr_al_iqr(p0)
  target <- if (family == "N") (width/unit)^2 else width/unit
  shape <- if (family == "N" && route == "U") 10 else 3
  scale <- target * stats::qgamma(.5, shape = shape)
  list(family = family, route = route, p0 = p0, reference_width = width,
    reference_gamma = if (family == "exAL") 0 else NULL,
    shape = shape, scale = scale, parameter_median = target,
    n0 = if (family == "N" && route == "U") 2*shape else NULL,
    S0 = if (family == "N" && route == "U") scale/shape else NULL,
    parameter = if (family == "N") "observation_variance" else "sigma",
    selected = FALSE)
}

rwm_exal_quantile <- function(probability, p0, gamma) {
  stopifnot(length(probability) == 1L, probability > 0, probability < 1,
    length(gamma) == 1L, is.finite(gamma))
  support <- qm3_support(p0)
  stopifnot(gamma > support[1], gamma < support[2])
  if (gamma == 0) return(cpr_al_quantile(probability, p0))
  cdf <- function(y) {
    ans <- qm3_exal_cdf(y, p0, gamma, tol = 1e-9)
    stopifnot(identical(ans$message, "OK"), is.finite(ans$value), ans$abs.error < 1e-7)
    ans$value - probability
  }
  lo <- -1; hi <- 1
  for (i in 1:60) {
    if (cdf(lo) <= 0 && cdf(hi) >= 0) break
    lo <- lo*2; hi <- hi*2
  }
  root <- stats::uniroot(cdf, c(lo, hi), tol = 1e-7)$root
  stopifnot(abs(cdf(root)) < 1e-7)
  root
}

rwm_gamma_quantile <- function(probability, p0, scale = 1, df = 5) {
  bounds <- stats::pt(qm3_support(p0)/scale, df)
  scale*stats::qt(bounds[1] + probability*diff(bounds), df)
}

rwm_build <- function(widths = c(.25, .5, 1), probs = c(.05,.2,.35,.5,.65,.8,.95)) {
  rows <- list(); i <- 0L
  for (family in c("N", "AL", "exAL"))
    for (route in if (family == "N") c("U", "M") else "U_and_M")
      for (p in if (family == "N") .5 else probs) for (width in widths) {
        x <- rwm_parameters(width, family, p, if (route == "U_and_M") "M" else route)
        param <- x$scale / stats::qgamma(1-c(.1,.5,.9), shape = x$shape)
        unit <- if (family == "N") diff(stats::qnorm(c(.25,.75))) else cpr_al_iqr(p)
        w <- if (family == "N") unit*sqrt(param) else unit*param
        i <- i+1L
        rows[[i]] <- data.frame(family=family, route=route, p0=p, width=width,
          shape=x$shape, scale=x$scale, parameter_median=x$parameter_median,
          n0=if(is.null(x$n0))NA_real_ else x$n0, S0=if(is.null(x$S0))NA_real_ else x$S0,
          reference_width_p10=w[1], reference_width_p50=w[2], reference_width_p90=w[3],
          exal_reference_only=family=="exAL", selected=FALSE)
      }
  sensitivity <- list(); i <- 0L
  for (p in probs) for (q in c(.1,.5,.9)) {
    gamma <- rwm_gamma_quantile(q,p)
    iqr <- rwm_exal_quantile(.75,p,gamma)-rwm_exal_quantile(.25,p,gamma)
    stopifnot(is.finite(iqr),iqr>0)
    i <- i+1L
    sensitivity[[i]] <- data.frame(p0=p,gamma_prior_probability=q,gamma=gamma,
      unit_exal_iqr=iqr,al_reference_iqr=cpr_al_iqr(p),
      width_ratio_to_gamma_zero=iqr/cpr_al_iqr(p))
  }
  list(parameters=do.call(rbind,rows),skewness_sensitivity=do.call(rbind,sensitivity))
}
