# Gaussian multivariate observation kernels only. Deterministic synthetic
# observations do not qualify source editions, real inputs, or any campaign.
m_mask_repo <- normalizePath(testthat::test_path("..", ".."))
m_mask_owner <- new.env(parent = globalenv())
for (file in c("00_constants.R", "02_model_spec.R", "03_vb_updates.R",
               "07_state_registry.R", "08_vb_cavi_exact.R"))
  sys.source(file.path(m_mask_repo,"R/unified/families/ndlm_main",file),envir=m_mask_owner)
sys.source(file.path(m_mask_repo,"R/model_audit/gaussian_reference.R"),envir=m_mask_owner)
m_mask_cpp_ready <- requireNamespace("Rcpp",quietly=TRUE) && requireNamespace("RcppArmadillo",quietly=TRUE)
if (m_mask_cpp_ready) {
  m_mask_cpp <- Sys.getenv("NDLM_M_MASK_CPP_PATH",file.path(m_mask_repo,
    "R/unified/families/ndlm_main/ndlm_kalman_backend.cpp"))
  m_mask_cache <- Sys.getenv("NDLM_M_MASK_CPP_CACHE",tempfile("ndlm-m-mask-cache-"))
  Rcpp::sourceCpp(m_mask_cpp,env=m_mask_owner,cacheDir=m_mask_cache,rebuild=FALSE)
}

m_mask_fixture <- function(mode="keep", full_horizon=FALSE, absent_gauge=FALSE, all_missing=FALSE) {
  x <- m_mask_owner$model_audit_gaussian_inputs()
  x$T <- 6L; x$y <- x$y[1:6];x$X <- x$X[1:6,,drop=FALSE]
  colnames(x$X) <- c("rain","soil")
  masks <- list(usgs=c(TRUE,FALSE,TRUE,FALSE,TRUE,FALSE),
                nws=c(TRUE,FALSE,FALSE,TRUE,TRUE,TRUE),
                glofas=c(TRUE,FALSE,TRUE,FALSE,FALSE,FALSE))
  if(absent_gauge) masks$usgs[] <- FALSE
  if(all_missing) masks <- lapply(masks,function(v) rep(FALSE,length(v)))
  for(source in names(masks)) {
    x$retros[[source]] <- x$retros[[source]][1:6]
    x$retros[[source]][!masks[[source]]] <- NA_real_
  }
  x$y <- x$retros$usgs
  if(full_horizon) {
    g <- outer(1:28,0:50,function(day,member) 1.1+.003*day+.002*member)
    n <- matrix(NA_real_,28,7);n[1:8,] <- outer(1:8,1:7,function(day,member) 1.05+.004*day+.003*member)
    x$forecast <- list(glofas=rowMeans(g),nws=c(rowMeans(n[1:8,,drop=FALSE]),rep(NA_real_,20)),
      glofas_members=g,nws_members=n,K_vec=c(nws=8L,glofas=28L),K_overlap=8L,K_max=28L,
      K_cap=28L,nws_len=8L,glofas_len=28L)
  }
  horizon <- x$forecast$K_max
  x$X_future <- cbind(rain=sin((6+seq_len(horizon))/3),soil=cos((6+seq_len(horizon))/4))
  cst <- m_mask_owner$model_audit_gaussian_constants(mode,max_iter=1L)
  cst$direct_regression <- list(enabled=TRUE,feature_names=c("soil","rain"),prior_variance=.7,discount=.9999)
  registry <- m_mask_owner$ndlm_exact_build_registry(x,cst)
  tau <- c(usgs=2,nws=3,glofas=5)
  historical <- m_mask_owner$ndlm_exact_hist_forward_pass(x,registry,tau,cst)
  sequence <- m_mask_owner$ndlm_exact_build_unified_sequence(x,registry,tau,historical$Q_hist,
    lapply(registry$lead_specs,function(s) diag(.08,s$state_dim)))
  list(inputs=x,constants=cst,registry=registry,historical=historical,sequence=sequence,masks=masks)
}

m_mask_manual_sse <- function(sequence,smoother) {
  total <- c(usgs=0,nws=0,glofas=0)
  for(t in seq_along(sequence$y)) {
    H <- sequence$H[[t]];y <- sequence$y[[t]]
    if(!length(y)) next
    error <- y-drop(H%*%smoother$smooth_mean[[t]])
    uncertainty <- rowSums((H%*%smoother$smooth_cov[[t]])*H)
    for(src in names(total)) total[src] <- total[src]+sum((error^2+uncertainty)[sequence$sources[[t]]==src])
  }
  total
}

testthat::test_that("source-specific history masks retain the full calendar and loading coordinates", {
  for(mode in c("keep","drop")) {
    f <- m_mask_fixture(mode);s <- f$sequence;r <- f$registry
    historical_sources <- unlist(s$sources[1:6],use.names=FALSE)
    testthat::expect_identical(as.integer(table(factor(historical_sources,levels=c("usgs","nws","glofas")))),c(3L,4L,2L))
    testthat::expect_length(s$y,6L+f$inputs$forecast$K_max)
    testthat::expect_length(s$y[[2]],0L)
    testthat::expect_identical(dim(s$H[[2]]),c(0L,r$hist_dim))
    testthat::expect_length(s$R[[2]],0L)
    testthat::expect_length(s$sources[[2]],0L)
    testthat::expect_identical(s$G[[2]],r$hist_G_list[[2]])
    testthat::expect_identical(s$Q[[2]],f$historical$Q_hist[[2]])
    expected_mean <- drop(r$hist_G_list[[2]]%*%f$historical$filter_mean[,1])
    expected_cov <- r$hist_G_list[[2]]%*%f$historical$filter_cov[,,1]%*%t(r$hist_G_list[[2]])+s$Q[[2]]
    testthat::expect_equal(f$historical$filter_mean[,2],expected_mean,tolerance=1e-10)
    testthat::expect_equal(f$historical$filter_cov[,,2],expected_cov,tolerance=1e-9)
    testthat::expect_true(all(is.finite(f$historical$filter_mean)))
    for(t in 1:6) for(j in seq_along(s$y[[t]]))
      testthat::expect_equal(s$H[[t]][j,r$idx_hist$beta],unname(f$inputs$X[t,c("soil","rain")]))
  }
})

testthat::test_that("masked multivariate smoothing agrees with independent joint precision", {
  if(!m_mask_cpp_ready) testthat::skip("RcppArmadillo unavailable")
  for(mode in c("keep","drop")) {
    f <- m_mask_fixture(mode);ref <- m_mask_owner$model_audit_gaussian_batch(f$sequence)
    for(backend in c("r","cpp")) {
      smooth <- m_mask_owner$ndlm_exact_state_sequence_smoother(f$sequence,backend,f$constants)
      for(key in c("smooth_mean","smooth_cov","lag_cov_next"))
        testthat::expect_equal(unlist(smooth[[key]]),unlist(ref[[key]]),tolerance=3e-7,info=paste(mode,backend,key))
      # An empty day is a prediction-only filtering step, even though subsequent
      # observations may inform its smoothed state through the evolution law.
      testthat::expect_equal(smooth$filter_mean[[2]],smooth$pred_mean[[2]],tolerance=1e-12)
      testthat::expect_equal(smooth$filter_cov[[2]],smooth$pred_cov[[2]],tolerance=1e-10)
      sigma <- m_mask_owner$ndlm_exact_sigma_update(f$sequence,smooth,c("usgs","nws","glofas"),f$constants)
      independent <- m_mask_manual_sse(f$sequence,ref)
      testthat::expect_equal(sigma$sse,independent,tolerance=3e-7)
      testthat::expect_equal(sigma$shape,f$constants$a_sigma+sigma$counts/2)
      testthat::expect_equal(sigma$rate,f$constants$b_sigma+independent/2,tolerance=3e-7)
    }
  }
})

testthat::test_that("full issued member counts and day-eight segmentation exclude absent rows", {
  if(!m_mask_cpp_ready) testthat::skip("RcppArmadillo unavailable")
  for(mode in c("keep","drop")) {
    f <- m_mask_fixture(mode,full_horizon=TRUE);s <- f$sequence;r <- f$registry
    testthat::expect_identical(as.integer(table(factor(unlist(s$sources),levels=c("usgs","nws","glofas")))),
      c(3L,60L,1430L))
    testthat::expect_identical(length(s$y[[6+8]]),58L)
    testthat::expect_identical(length(s$y[[6+9]]),51L)
    testthat::expect_false("nws"%in%s$sources[[6+9]])
    testthat::expect_equal(nrow(s$G[[6+9]]),nrow(s$G[[6+8]])-7L)
    testthat::expect_equal(ncol(s$G[[6+9]]),nrow(s$G[[6+8]]))
    for(k in c(1L,8L,9L,28L)) {
      testthat::expect_identical(length(r$lead_specs[[k]]$idx_transfer),if(mode=="keep")3L else 0L)
      testthat::expect_length(r$lead_specs[[k]]$idx_beta,2L)
    }
    outputs <- lapply(c("r","cpp"),function(b) m_mask_owner$ndlm_exact_state_sequence_smoother(s,b,f$constants))
    for(key in c("smooth_mean","smooth_cov","lag_cov_next"))
      testthat::expect_equal(unlist(outputs[[1]][[key]]),unlist(outputs[[2]][[key]]),tolerance=3e-7,info=paste(mode,key))
    for(smooth in outputs) {
      sigma <- m_mask_owner$ndlm_exact_sigma_update(s,smooth,c("usgs","nws","glofas"),f$constants)
      testthat::expect_identical(sigma$counts,c(usgs=3L,nws=60L,glofas=1430L))
      testthat::expect_identical(sigma$shape,f$constants$a_sigma+c(usgs=3,nws=60,glofas=1430)/2)
      testthat::expect_equal(sigma$rate,f$constants$b_sigma+m_mask_manual_sse(s,smooth)/2,tolerance=1e-9)
    }
  }
})

testthat::test_that("an entirely absent gauge retains its prior variance factor", {
  for(mode in c("keep","drop")) {
    f <- m_mask_fixture(mode,absent_gauge=TRUE)
    smooth <- m_mask_owner$ndlm_exact_state_sequence_smoother(f$sequence,"r",f$constants)
    sigma <- m_mask_owner$ndlm_exact_sigma_update(f$sequence,smooth,c("usgs","nws","glofas"),f$constants)
    testthat::expect_identical(sigma$counts[["usgs"]],0L)
    testthat::expect_identical(sigma$sse[["usgs"]],0)
    testthat::expect_identical(sigma$shape[["usgs"]],f$constants$a_sigma)
    testthat::expect_identical(sigma$rate[["usgs"]],f$constants$b_sigma)
    testthat::expect_true(all(is.finite(unlist(smooth$smooth_mean))))
    testthat::expect_true(all(is.finite(unlist(smooth$smooth_cov))))
    testthat::expect_true(all(sigma$counts[c("nws","glofas")]>0L))
  }
})

testthat::test_that("wholly absent historical sources preserve daily evolution without invented likelihood", {
  for(mode in c("keep","drop")) {
    f <- m_mask_fixture(mode,all_missing=TRUE);r <- f$registry;h <- f$historical
    testthat::expect_true(all(lengths(f$sequence$y[1:6])==0L))
    testthat::expect_identical(h$loglik,0)
    for(t in 2:6) {
      testthat::expect_equal(h$filter_mean[,t],drop(r$hist_G_list[[t]]%*%h$filter_mean[,t-1L]),tolerance=1e-10)
      testthat::expect_true(all(is.finite(h$Q_hist[[t]])))
    }
    # Forecast product members remain observations; history absence must not
    # remove those later product contributions or fabricate future gauge data.
    smooth <- m_mask_owner$ndlm_exact_state_sequence_smoother(f$sequence,"r",f$constants)
    sigma <- m_mask_owner$ndlm_exact_sigma_update(f$sequence,smooth,c("usgs","nws","glofas"),f$constants)
    testthat::expect_identical(sigma$counts,c(usgs=0L,nws=6L,glofas=8L))
  }
})
