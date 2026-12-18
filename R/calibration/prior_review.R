# Bounded component-prior implications. No fitter or posterior update is called.
cpr_need <- function(ok, message) if(!isTRUE(ok))stop(message,call.=FALSE)

cpr_transfer_design <- function(X, lambda) {
  X <- as.matrix(X)
  cpr_need(is.numeric(X) && nrow(X)==28L && ncol(X)>0L && all(is.finite(X)) &&
    length(lambda)==1L && is.finite(lambda) && lambda>0 && lambda<1,"Invalid prior response design")
  # Constant coefficients, zeta_0=0: zeta_h=lambda*zeta_(h-1)+x_h'psi.
  out <- X
  if(nrow(X)>1L)for(h in 2:nrow(X))out[h,] <- lambda*out[h-1L,]+X[h,]
  out
}

cpr_truncated_t <- function(n, support, location=0, scale=1, df=5) {
  cpr_need(length(n)==1L && n>=1 && n==floor(n) && length(support)==2L &&
    all(is.finite(support)) && diff(support)>0 && is.finite(location) &&
    is.finite(scale) && scale>0 && is.finite(df) && df>0,"Invalid skewness prior")
  bounds <- stats::pt((support-location)/scale,df)
  if(diff(bounds)>1e-8) {
    gamma <- location+scale*stats::qt(stats::runif(n,bounds[1],bounds[2]),df)
  } else {
    # Avoid cancellation for the extremely wide legacy t prior. Rejection from
    # a uniform envelope samples the same density, rather than declaring it uniform.
    mode <- min(max(location,support[1]),support[2])
    logmax <- stats::dt((mode-location)/scale,df,log=TRUE)
    gamma <- numeric()
    proposals <- 0L
    while(length(gamma)<n && proposals<1024*n) {
      m <- min(max(2L*(n-length(gamma)),64L),1024*n-proposals)
      z <- stats::runif(m,support[1],support[2])
      take <- log(stats::runif(m)) <= stats::dt((z-location)/scale,df,log=TRUE)-logmax
      gamma <- c(gamma,z[take]);proposals <- proposals+m
    }
    cpr_need(length(gamma)>=n,"Skewness prior sampler budget exhausted")
    gamma <- head(gamma,n)
  }
  cpr_need(all(is.finite(gamma)) && all(gamma>support[1] & gamma<support[2]),
    "Skewness draws must remain strictly inside their support")
  gamma
}

cpr_quantile_residual <- function(sigma, gamma, p0, map=qm3_map) {
  cpr_need(length(sigma)==length(gamma) && all(is.finite(sigma)) && all(sigma>0) &&
    all(is.finite(gamma)) && length(p0)==1L && p0>0 && p0<1,"Invalid quantile prior draws")
  z <- map(p0,gamma)
  cpr_need(all(z$p>0 & z$p<1),"Non-admissible exAL probability")
  n <- length(sigma);v <- stats::rexp(n)
  # Original-v normal/exponential/half-normal representation; gamma=0 is AL.
  sigma*(z$A*v+sqrt(z$B*v)*stats::rnorm(n)+z$k*abs(stats::rnorm(n)))
}

cpr_al_quantile <- function(u,p)ifelse(u<p,log(u/p)/(1-p),-log((1-u)/(1-p))/p)
cpr_al_iqr <- function(p)cpr_al_quantile(.75,p)-cpr_al_quantile(.25,p)

cpr_quantile_state_anchor <- function(repo,route,Y,p0=.5) {
  path <- file.path(repo,qm3_routes[[route]])
  e <- new.env(parent=baseenv());e$Y <- Y;e$p0 <- p0;e$ppx <- 3L
  e$sd <- stats::sd;e$qnorm <- stats::qnorm
  owner <- qm3_top_function(path,"objective_deltas",new.env(parent=baseenv()))
  parts <- as.list(body(owner))[-1L]
  for(name in c("s_yy","m_yy","kk")) {
    found <- Filter(function(x)qm3_assignment(x,name),parts)
    cpr_need(length(found)==1L,paste("Ambiguous actual quantile prior constructor",route,name))
    eval(found[[1]],e)
  }
  # Read the exact transfer C0 expression in the routed constructor. Do not
  # substitute the differently scaled R/environmetrics setup module.
  hits <- list()
  walk <- function(x) {
    if(!is.call(x) && !is.expression(x) && !is.pairlist(x))return(invisible(NULL))
    if(is.call(x) && length(x)==3L && identical(x[[1]],as.name("<-")) &&
       identical(paste(deparse(x[[2]]),collapse=""),"model$C0") &&
       is.call(x[[3]]) && identical(x[[3]][[1]],as.name("bdiag")) &&
       length(x[[3]])==3L && "ppx" %in% all.names(x[[3]][[3]]))hits[[length(hits)+1L]] <<- x[[3]][[3]]
    for(i in seq_along(x)) {
      if(identical(x[[i]],quote(expr=)))next
      walk(x[[i]])
    }
  }
  walk(body(owner));cpr_need(length(hits)==1L,"Ambiguous transfer prior covariance expression")
  variance <- diag(eval(hits[[1]],e))
  cpr_need(length(variance)==3L && all(is.finite(variance)) && all(variance>0),"Invalid transfer prior covariance")
  list(source=path,source_sha256=digest::digest(file=path,algo="sha256"),
    source_expression=paste(deparse(hits[[1]]),collapse=""),
    history_sd=e$s_yy,kk=e$kk,zeta_variance=variance[1],psi_variance=variance[-1],
    covariance_units="analysis_state_covariance",empirical_scope=if(route=="U")"gauge"else"gauge_and_products")
}

cpr_predictive_summaries <- function(X,lambda,anchor,sigma,gamma,p0,family,
    direct_variance=.7,baseline=0,keep_transfer=TRUE) {
  n <- length(sigma);H <- nrow(X);r <- ncol(X)
  cpr_need(n>=64L && n<=8192L && H==28L && length(anchor$psi_variance)==r &&
    is.finite(direct_variance) && direct_variance>0,"Bounded prior dimensions required")
  conditional <- identical(anchor$covariance_units,"conditional_on_common_sigma2")
  multiplier <- if(conditional)sqrt(sigma)else rep(1,n)
  beta <- matrix(stats::rnorm(n*r),n,r)*sqrt(direct_variance)*multiplier
  psi <- sweep(matrix(stats::rnorm(n*r),n,r),2,sqrt(anchor$psi_variance),"*")*multiplier
  zeta <- stats::rnorm(n)*sqrt(anchor$zeta_variance)*multiplier
  direct <- beta%*%t(X)
  transfer <- if(keep_transfer)psi%*%t(cpr_transfer_design(X,lambda))+
    outer(zeta,lambda^(1:H))else matrix(0,n,H)
  location <- baseline+direct+transfer
  # Coefficients and initial zeta are held fixed along a draw. No discount/IW
  # innovation is imputed without a learned historical W_T anchor.
  residual <- vapply(1:H,function(h)if(family=="N")stats::rnorm(n)*sqrt(sigma)else
    cpr_quantile_residual(sigma,gamma,p0),numeric(n))
  predictive <- location+residual
  probs <- c(.05,.25,.5,.75,.95)
  q <- function(x)apply(x,2,stats::quantile,probs=probs,names=FALSE,type=7)
  qp <- q(predictive);ql <- q(location);qd <- q(direct);qt <- q(transfer);qr <- q(residual)
  list(per_lead=data.frame(lead=1:H,location_q05=ql[1,],location_q95=ql[5,],
      direct_width90=qd[5,]-qd[1,],transfer_width90=qt[5,]-qt[1,],
      residual_width90=qr[5,]-qr[1,],predictive_q05=qp[1,],predictive_q50=qp[3,],predictive_q95=qp[5,],
      negative_log_fraction=colMeans(predictive<0),
      inverse_overflow_fraction=colMeans(predictive>log(.Machine$double.xmax))),
    residual_prior_quantiles=as.numeric(stats::quantile(as.numeric(residual),probs,names=FALSE)),
    draws_saved=FALSE,process_innovations_simulated=FALSE,posterior_forecast=FALSE)
}
