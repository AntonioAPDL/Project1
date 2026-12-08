# Kernel qualification only: synthetic observations, no input-source adoption or
# production fitting. The full calendar is retained, including empty days.
mask_repo <- normalizePath(testthat::test_path("..", ".."))
mask_owner <- new.env(parent = globalenv())
sys.source(file.path(mask_repo, "R/unified/families/ndlm_univar/02_model_spec.R"), envir = mask_owner)
mask_cpp_ready <- requireNamespace("Rcpp", quietly = TRUE) && requireNamespace("RcppArmadillo", quietly = TRUE)
if (mask_cpp_ready) {
  mask_cpp <- Sys.getenv("NDLM_MASK_CPP_PATH", file.path(mask_repo,
    "R/unified/families/ndlm_univar/ndlm_univar_kalman_backend.cpp"))
  mask_cache <- Sys.getenv("NDLM_MASK_CPP_CACHE", tempfile("ndlm-mask-cache-"))
  Rcpp::sourceCpp(mask_cpp, env = mask_owner, cacheDir = mask_cache, rebuild = FALSE)
}
mask_stabilization <- list(cov_eig_floor = 1e-12, cov_eig_cap = 1e8, cov_diag_jitter = 0)

mask_fixture <- function(y = c(.4, NA_real_, -.3, NA_real_, .8, NA_real_)) {
  n <- length(y); p <- 3L
  G <- array(0, c(p,p,n)); W <- G
  for (t in seq_len(n)) {
    G[,,t] <- matrix(c(.98, -.03, .01, .08, .96, -.04, -.02, .03, 1.01), p)
    W[,,t] <- matrix(c(.07,.012,-.004,.012,.05,.006,-.004,.006,.04), p) * (1 + t/20)
  }
  list(y = y, F_mat = cbind(1, seq(.2,.5,length.out=n), cos(seq_len(n)/3)),
       G_array = G, W_star_array = W, discount_mat = NULL, m0 = c(.2,-.1,.3),
       C0_star = matrix(c(.7,.13,-.09,.13,.5,.04,-.09,.04,.6),p), n0 = 8, S0 = 1.4)
}

mask_oracle <- function(fixture) {
  # Independent multivariate conditional-normal recursion: no production helper
  # or numerical stabilization is used for these well-conditioned matrices.
  v <- fixture; p <- length(v$m0); nt <- length(v$y)
  m <- v$m0; C <- v$C0_star; degrees <- v$n0; scale <- v$S0
  means <- predicted <- matrix(NA_real_,p,nt)
  covariances <- predictions <- array(NA_real_,c(p,p,nt))
  counts <- scales <- numeric(nt)
  for (t in seq_len(nt)) {
    G <- v$G_array[,,t]; F <- v$F_mat[t,]
    a <- as.vector(G %*% m); R <- G %*% C %*% t(G) + v$W_star_array[,,t]
    predicted[,t] <- a; predictions[,,t] <- R
    if (is.na(v$y[t])) { m <- a; C <- R } else {
      e <- v$y[t] - sum(F*a); Q <- 1 + drop(t(F) %*% R %*% F)
      cross <- drop(R %*% F)
      m <- a + cross * e/Q; C <- R - tcrossprod(cross)/Q
      scale <- (degrees*scale + e*e/Q)/(degrees+1); degrees <- degrees+1
    }
    means[,t] <- m; covariances[,,t] <- C
    counts[t] <- degrees; scales[t] <- scale
  }
  list(m=means,C_star=covariances,a=predicted,R_star=predictions,n=counts,S=scales)
}

mask_forward <- function(v, backend) do.call(mask_owner$ndlm_univar_filter_forward,
  c(v, list(backend=backend,stabilization=mask_stabilization)))

testthat::test_that("NA scalar performs only the full multidimensional daily prediction", {
  v <- mask_fixture()
  args <- list(F_t=v$F_mat[1,],G_t=v$G_array[,,1],W_star_t=v$W_star_array[,,1],
               y_t=NA_real_,m_prev=v$m0,C_prev_star=v$C0_star,n_prev=v$n0,S_prev=v$S0,
               stabilization=mask_stabilization)
  for (backend in if (mask_cpp_ready) c("r","cpp") else "r") {
    out <- do.call(mask_owner$ndlm_univar_filter_step,c(args,list(backend=backend)))
    a <- drop(args$G_t %*% args$m_prev)
    R <- args$G_t %*% args$C_prev_star %*% t(args$G_t) + args$W_star_t
    testthat::expect_equal(drop(out$m),a,tolerance=1e-11)
    testthat::expect_equal(out$C_star,R,tolerance=1e-11)
    testthat::expect_identical(out$C_star,out$R_star)
    testthat::expect_equal(drop(out$A),rep(0,3))
    testthat::expect_true(is.na(out$e) && !is.nan(out$e))
    testthat::expect_identical(out$n,args$n_prev)
    testthat::expect_identical(out$S,args$S_prev)
    testthat::expect_true(all(is.finite(c(out$f,out$Q_star,out$Q_scale,out$post_var_actual))))
  }
})

testthat::test_that("interior trailing and all-NA histories match independent full-covariance oracle", {
  if (!mask_cpp_ready) testthat::skip("RcppArmadillo unavailable")
  histories <- list(c(.4,NA,-.3,NA,.8,NA), c(.4,-.2,.1,NA,NA,NA), rep(NA_real_,6))
  for (y in histories) {
    v <- mask_fixture(y); oracle <- mask_oracle(v)
    outputs <- lapply(c("r","cpp"),function(b) mask_forward(v,b))
    for (out in outputs) {
      for (key in names(oracle)) testthat::expect_equal(out[[key]],oracle[[key]],tolerance=1e-9,info=key)
      testthat::expect_identical(as.numeric(out$n),v$n0+cumsum(!is.na(y)))
      testthat::expect_identical(is.na(out$e),is.na(y))
      testthat::expect_false(any(is.nan(out$e)))
      for (t in which(is.na(y))) {
        testthat::expect_identical(out$m[,t],out$a[,t])
        testthat::expect_identical(out$C_star[,,t],out$R_star[,,t])
        testthat::expect_equal(out$A[,t],rep(0,3))
        testthat::expect_identical(out$S[t],if(t==1L)v$S0 else out$S[t-1L])
      }
    }
    for (key in c("m","C_star","a","R_star","n","S","f","Q_star","A"))
      testthat::expect_equal(outputs[[1]][[key]],outputs[[2]][[key]],tolerance=1e-9,info=key)
    if (all(is.na(y))) {
      testthat::expect_equal(outputs[[1]]$n,rep(v$n0,length(y)))
      testthat::expect_equal(outputs[[1]]$S,rep(v$S0,length(y)))
      testthat::expect_false(isTRUE(all.equal(outputs[[1]]$R_star[,,6],v$C0_star)))
    }
  }
})

testthat::test_that("discount evolution continues through unavailable days", {
  if (!mask_cpp_ready) testthat::skip("RcppArmadillo unavailable")
  v <- mask_fixture(rep(NA_real_,6)); v["W_star_array"] <- list(NULL)
  v$discount_mat <- matrix(.02,3,3)
  for (backend in c("r","cpp")) {
    out <- mask_forward(v,backend)
    testthat::expect_equal(out$n,rep(v$n0,6))
    testthat::expect_equal(out$S,rep(v$S0,6))
    for (t in 1:6) {
      testthat::expect_equal(out$W_star[,,t],v$discount_mat*out$P_star[,,t],tolerance=1e-9)
      testthat::expect_equal(out$C_star[,,t],out$P_star[,,t]+out$W_star[,,t],tolerance=1e-9)
    }
  }
})

testthat::test_that("masked histories still support finite smoothing and forecasting in both backends", {
  if (!mask_cpp_ready) testthat::skip("RcppArmadillo unavailable")
  for (y in list(c(.4,NA,-.3,NA,.8,NA),rep(NA_real_,6))) {
    v <- mask_fixture(y); outputs <- list()
    for (backend in c("r","cpp")) {
      f <- mask_forward(v,backend); t <- length(y)
      sm <- mask_owner$ndlm_univar_backward_smoother(m_mat=f$m,C_star_cube=f$C_star,
        a_mat=f$a,R_star_cube=f$R_star,G_array=v$G_array,n_T=f$n[t],S_T=f$S[t],
        backend=backend,stabilization=mask_stabilization)
      fc <- mask_owner$ndlm_univar_forecast_h(F_future=v$F_mat[1:3,],G_future=v$G_array[,,1:3],
        W_star_future=v$W_star_array[,,1:3],discount_mat=NULL,m_t=f$m[,t],C_t_star=f$C_star[,,t],
        n_t=f$n[t],S_t=f$S[t],backend=backend,stabilization=mask_stabilization)
      testthat::expect_true(all(is.finite(sm$a_smooth)) && all(is.finite(sm$R_smooth_star)))
      testthat::expect_true(all(is.finite(fc$a)) && all(is.finite(fc$R_star)) && all(is.finite(fc$Q_scale)))
      outputs[[backend]] <- list(smooth=sm,forecast=fc)
    }
    for (key in c("a_smooth","R_smooth_star","R_smooth_scale"))
      testthat::expect_equal(outputs$r$smooth[[key]],outputs$cpp$smooth[[key]],tolerance=1e-8)
    for (key in c("a","R_star","f","Q_star","Q_scale"))
      testthat::expect_equal(outputs$r$forecast[[key]],outputs$cpp$forecast[[key]],tolerance=1e-8)
  }
})

testthat::test_that("invalid responses are refused rather than interpreted as absent", {
  v <- mask_fixture()
  args <- list(F_t=v$F_mat[1,],G_t=v$G_array[,,1],W_star_t=v$W_star_array[,,1],
               y_t=0,m_prev=v$m0,C_prev_star=v$C0_star,n_prev=v$n0,S_prev=v$S0)
  for (bad in list(NaN,Inf,-Inf,numeric(0),c(.2,.3),"not-a-number")) {
    args$y_t <- bad
    testthat::expect_error(do.call(mask_owner$ndlm_univar_filter_step_r,args),"one finite numeric")
  }
  for (bad in list(NaN,Inf,-Inf)) {
    v$y[2] <- bad
    for (backend in if(mask_cpp_ready)c("r","cpp") else "r")
      testthat::expect_error(mask_forward(v,backend),"finite observations or NA")
    if(mask_cpp_ready) {
      args$y_t <- bad
      testthat::expect_error(do.call(mask_owner$ndlm_univar_filter_step_cpp,args),"finite or NA")
    }
  }
  if(mask_cpp_ready) {
    args$y_t <- c(.2,.3)
    testthat::expect_error(do.call(mask_owner$ndlm_univar_filter_step_cpp,args))
  }
})

testthat::test_that("complete-data kernels retain frozen baseline arithmetic and default backend", {
  testthat::expect_identical(formals(mask_owner$ndlm_univar_filter_forward)$backend,"cpp")
  v <- mask_fixture(c(.4,-.2,-.3,.1,.8,.5)); oracle <- mask_oracle(v)
  for (backend in if(mask_cpp_ready)c("r","cpp") else "r") {
    out <- mask_forward(v,backend)
    for (key in names(oracle)) testthat::expect_equal(out[[key]],oracle[[key]],tolerance=1e-9)
  }
  baseline_r <- Sys.getenv("NDLM_MASK_BASELINE_R_PATH","")
  baseline_cpp <- Sys.getenv("NDLM_MASK_BASELINE_CPP_PATH","")
  if(!nzchar(baseline_r) || !nzchar(baseline_cpp)) testthat::skip("frozen baseline comparison requires explicit baseline paths")
  old <- new.env(parent=globalenv());sys.source(baseline_r,envir=old)
  if(mask_cpp_ready) Rcpp::sourceCpp(baseline_cpp,env=old,
    cacheDir=file.path(mask_cache,"baseline"),rebuild=FALSE)
  for (backend in if(mask_cpp_ready)c("r","cpp") else "r") {
    before <- do.call(old$ndlm_univar_filter_forward,c(v,list(backend=backend,stabilization=mask_stabilization)))
    after <- mask_forward(v,backend)
    testthat::expect_identical(after,before)
  }
})
