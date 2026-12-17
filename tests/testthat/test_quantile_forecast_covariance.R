library(testthat)
root <- normalizePath(test_path("..", ".."))
source(file.path(root, "R/model_audit/quantile_forecast_covariance.R"))
source(file.path(root, "R/model_audit/quantile_native_v3.R"))

test_that("IW posterior concentration, covariance mean and precision agree", {
  anchor <- matrix(c(.2,.03,.03,.1),2)
  scatter <- matrix(c(.4,.02,.02,.3),2)
  z <- qcov_update(anchor, scatter, 5, 1.2)
  expect_equal(z$prior_nu, 8)
  expect_equal(z$nu, 9)
  expect_equal(z$S, 6*anchor+scatter, tolerance=1e-14)
  expect_equal(z$mean, (6*anchor+scatter)/6, tolerance=1e-14)
  expect_equal(z$expected_precision, 9*solve(6*anchor+scatter), tolerance=1e-13)
  expect_equal(z$state_covariance, solve(z$expected_precision), tolerance=1e-13)
  expect_gt(max(abs(z$mean-z$state_covariance)), .01)
  expect_lte(z$prior_plus_entropy, 1e-12)
  expect_equal(qcov_update(anchor,scatter,365,1)$mean, (365*anchor+scatter)/366)
})

test_that("scalar IW moments and entropy agree with independently integrated IG", {
  z <- qcov_iw(matrix(.25), 2)
  shape <- z$nu/2; rate <- z$S[1,1]/2
  logpdf <- function(w) shape*log(rate)-lgamma(shape)-(shape+1)*log(w)-rate/w
  # Integrate on log(W), with its Jacobian; no calls to production moments.
  density <- function(t) exp(logpdf(exp(t))+t)
  ref <- function(f) integrate(function(t) f(t)*density(t),-35,35,
    rel.tol=1e-10,subdivisions=1000)$value
  expect_equal(ref(function(t) 0*t+1),1,tolerance=1e-10)
  expect_equal(ref(exp),z$mean[1,1],tolerance=1e-10)
  expect_equal(ref(function(t) exp(-t)),z$expected_precision[1,1],tolerance=1e-10)
  expect_equal(ref(identity),z$expected_logdet,tolerance=1e-10)
  expect_equal(ref(function(t) -logpdf(exp(t))),z$entropy,tolerance=1e-10)
})

# Independently specified rectangular Gaussian sequence, including two direct-
# or common-state coordinates and a two-coordinate transfer tail. Build dense
# covariance contrasts rather than using the production lag-scatter expression.
covariance_dense_fixture <- function(keep) {
  ds <- if(keep)c(6L,5L)else c(4L,3L)
  qmeans <- lapply(ds,function(d) array(rep(qnative_spd(d,.16),2),c(d,d,2)))
  G <- lapply(ds,function(d) {
    g <- diag(.9,d);g[1,2]<-.12
    array(c(g,g+diag(.01,d)),c(d,d,2))
  })
  sequence <- list(m0=seq(-.2,.3,length.out=6),C0=qnative_spd(6),
    H=list(diag(6)),G=list(diag(6)),Q=list(diag(6)),R=list(diag(.2,6)),
    y=list(seq(.1,.6,length.out=6)))
  previous_dimension <- 6L
  for(j in 1:2)for(h in 1:2) {
    d <- ds[j]
    # The independent selectors explicitly drop the disappearing discrepancy,
    # retaining coordinates 5:6 as transfer states for the keep structure.
    ids <- if(previous_dimension==d)seq_len(d) else
      if(keep)c(1L,2L,3L,5L,6L)else seq_len(d)
    A <- matrix(0,d,previous_dimension); A[,ids] <- G[[j]][,,h]
    sequence$G[[length(sequence$G)+1L]] <- A
    sequence$Q[[length(sequence$Q)+1L]] <- qmeans[[j]][,,h]*7/(d+8)
    sequence$H[[length(sequence$H)+1L]] <- diag(d)[1:2,,drop=FALSE]
    sequence$R[[length(sequence$R)+1L]] <- diag(c(.15,.3))
    sequence$y[[length(sequence$y)+1L]] <- c(.2+.1*j,-.1+.05*h)
    previous_dimension <- d
  }
  ref <- qnative_dense(sequence)
  prefixes <- lapply(1:5,function(i)qnative_dense(qnative_prefix(sequence,i)))
  theta <- list(sm=matrix(ref$means[[1]],6,1),sC=array(ref$covs[[1]],c(6,6,1)),
    fC=array(prefixes[[1]]$covs[[1]],c(6,6,1)), W_T=qnative_spd(6,.05),
    sm_ens=list(),sC_ens=list(),fC_ens=list())
  oracle <- list()
  for(j in 1:2) {
    indices <- (2*j):(2*j+1L);d<-ds[j]
    theta$sm_ens[[j]]<-do.call(cbind,ref$means[indices])
    theta$sC_ens[[j]]<-array(unlist(ref$covs[indices]),c(d,d,2))
    theta$fC_ens[[j]]<-array(unlist(lapply(indices,function(i)prefixes[[i]]$covs[[i]])),c(d,d,2))
    oracle[[j]]<-array(NA_real_,c(d,d,2))
    for(h in 1:2) {
      i<-indices[h]; pair<-c(ref$ids[[i-1L]],ref$ids[[i]])
      D<-cbind(-sequence$G[[i]],diag(d));r<-drop(D%*%ref$mean[pair])
      oracle[[j]][,,h]<-D%*%ref$covariance[pair,pair]%*%t(D)+tcrossprod(r)
    }
  }
  list(theta=theta,G=G,means=qmeans,oracle=oracle)
}

test_that("RTS innovation scatter equals independent dense covariance contrasts", {
  for(keep in c(FALSE,TRUE)) {
    f<-covariance_dense_fixture(keep)
    z<-qcov_scatter(f$theta,f$G,f$means,7,keep,2L)
    for(j in 1:2)expect_equal(z[[j]],f$oracle[[j]],tolerance=1e-11)
    out<-qcov_driver_update(f$theta,f$G,f$means,7,5,1.2,keep,2,1,1)
    expect_equal(out$metadata$updated_concentration,6)
    expect_false(out$metadata$global_fixed_model_ELBO_certified)
    expect_lte(out$metadata$prior_plus_entropy,1e-10)
    expect_equal(qcov_driver_update(f$theta,f$G,f$means,7,5,1.2,keep,2,NA_real_,NA_real_)$means,
      out$means)
    expect_error(qcov_driver_update(f$theta,f$G,f$means,7,5,1.2,keep,2,.5,1),"undamped")
  }
})

test_that("invalid factors and unqualified real-data activation are refused", {
  expect_error(qcov_iw(diag(2),0),"concentration")
  expect_error(qcov_iw(diag(c(1,-1)),5),"Inadmissible")
  expect_error(qcov_update(diag(2),diag(3),5,1),"dimensions")
  expect_error(qcov_update(diag(2),diag(c(1,-1)),5,1),"Inadmissible")
  old<-Sys.getenv(c("QUANTILE_FORECAST_COVARIANCE_METHOD","QUANTILE_SCALE_FACTOR_MODE",
    "MODEL_REAL_DIAGNOSTIC_MANIFEST"),unset=NA_character_)
  on.exit({Sys.unsetenv(names(old));present<-!is.na(old)
    if(any(present))do.call(Sys.setenv,as.list(old[present]))},add=TRUE)
  Sys.unsetenv("QUANTILE_FORECAST_COVARIANCE_METHOD")
  expect_false(qcov_context(5,4041)$enabled)
  Sys.setenv(QUANTILE_FORECAST_COVARIANCE_METHOD="iw_coordinate",
    QUANTILE_SCALE_FACTOR_MODE="structured_ig")
  env<-new.env();env$.audit_cpp<-function(...)NULL;env$USE_PREV<-FALSE
  Sys.unsetenv("MODEL_REAL_DIAGNOSTIC_MANIFEST")
  expect_true(qcov_context(5,48,env)$enabled)
  expect_error(qcov_context(5,4041,env),"bounded")
  Sys.setenv(MODEL_REAL_DIAGNOSTIC_MANIFEST="existing-diagnostic")
  expect_error(qcov_context(5,48,env),"bounded")
})

test_that("real IW activation requires the installed diagnostic guard and fresh state", {
  keys<-c("QUANTILE_FORECAST_COVARIANCE_METHOD","QUANTILE_SCALE_FACTOR_MODE",
    "MODEL_REAL_DIAGNOSTIC_MANIFEST","QUANTILE_FACTOR_SCOPE")
  old<-Sys.getenv(keys,unset=NA_character_)
  on.exit({Sys.unsetenv(keys);present<-!is.na(old)
    if(any(present))do.call(Sys.setenv,as.list(old[present]))},add=TRUE)
  Sys.setenv(QUANTILE_FORECAST_COVARIANCE_METHOD="iw_coordinate",
    QUANTILE_SCALE_FACTOR_MODE="structured_ig",MODEL_REAL_DIAGNOSTIC_MANIFEST="fixture-bound-manifest",
    QUANTILE_FACTOR_SCOPE="diagnostic_real")
  env<-new.env();env$.audit_cpp<-function(...)NULL;env$USE_PREV<-FALSE
  expect_error(qcov_context(365,4041,env),"bounded")
  env$.audit_qcov_real_guard<-function(n)identical(n,4041)
  expect_true(qcov_context(365,4041,env)$enabled)
  expect_error(qcov_context(365,4040,env),"bounded")
  env$USE_PREV<-TRUE
  expect_error(qcov_context(365,4041,env),"fresh")
  env$USE_PREV<-FALSE
  env$.audit_qcov_real_guard<-function(n)FALSE
  expect_error(qcov_context(365,4041,env),"bounded")
  Sys.setenv(QUANTILE_FORECAST_COVARIANCE_METHOD="legacy_plugin")
  expect_false(qcov_context(365,4041,env)$enabled)
})
