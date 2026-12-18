# Translate an explicitly requested menu entry to existing constructor controls.
# Returns values only: never changes the environment, selects a prior or fits.
calibration_width_prior_controls <- function(width, variant, p0 = NULL,
    gamma_prior = NULL) {
  route <- calibration_prior_route(variant)
  need <- calibration_prior_require
  need(length(width)==1L && is.numeric(width) && is.finite(width) &&
    width %in% c(.25,.5,1), "Request one declared residual-width menu entry")
  if(route$family=="N") {
    need(is.null(p0) && is.null(gamma_prior), "Gaussian prior has no quantile/skewness controls")
    x <- rwm_parameters(width,"N",route=if(route$multivariate)"M"else"U")
    values <- if(route$multivariate)c(NDLM_A_SIGMA=x$shape,NDLM_B_SIGMA=x$scale)else
      c(NDLM_UNIV_N0=x$n0,NDLM_UNIV_S0=x$S0)
  } else {
    need(is.numeric(p0) && length(p0)==1L && is.finite(p0) &&
      any(abs(p0-c(.05,.2,.35,.5,.65,.8,.95))<1e-12), "Declare a registered quantile probability")
    x <- rwm_parameters(width,route$family,p0,if(route$multivariate)"M"else"U")
    # Constructors accept moments, not inverse-gamma shape/scale directly.
    mean <- x$scale/(x$shape-1)
    variance <- mean^2/(x$shape-2)
    values <- c(DISC_GAMSIG_PRIOR_SIGMA_MEAN=mean,DISC_GAMSIG_PRIOR_SIGMA_VARIANCE=variance)
    if(route$family=="exAL") {
      need(is.list(gamma_prior) && setequal(names(gamma_prior),c("location","scale","df")) &&
        all(vapply(gamma_prior,function(x)is.numeric(x) && length(x)==1L && is.finite(x),TRUE)) &&
        gamma_prior$scale>0 && gamma_prior$df>0, "Declare the exAL skewness prior explicitly")
      values <- c(values,DISC_GAMSIG_PRIOR_GAMMA_LOCATION=gamma_prior$location,
        DISC_GAMSIG_PRIOR_GAMMA_SCALE=gamma_prior$scale,DISC_GAMSIG_PRIOR_GAMMA_DF=gamma_prior$df)
    } else need(is.null(gamma_prior), "AL has no active continuous skewness prior")
  }
  list(kind="explicit_width_prior_control_request_v1",variant=variant,parameters=x,
    environment=stats::setNames(sprintf("%.17g",values),names(values)),
    skewness_prior=gamma_prior,selected=FALSE,fitting_authorized=FALSE)
}
