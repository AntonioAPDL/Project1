root <- normalizePath(testthat::test_path('..','..'))
source(file.path(root,'R/calibration/shared_gaussian_consumer.R'))
owner <- shared_gaussian_owner(root)
sys.source(file.path(root,'R/model_audit/gaussian_reference.R'),owner)

testthat::test_that('extra features enter actual Gaussian loadings, priors and evolution once', {
  withr::local_envvar(c(CALIBRATION_CODE_ROOT=root))
  for(p in 2:4) {
    x<-owner$model_audit_gaussian_inputs();n<-x$T
    names<-c('PPT','SOIL','PPT_antecedent3','PPT_x_SOIL')[1:p]
    x$X<-matrix(sin(seq_len(n*p)/7),n,p,dimnames=list(NULL,names))
    x$X_future<-matrix(cos(seq_len(4*p)/11),4,p,dimnames=list(NULL,names))
    x$X_hist<-x$X
    direct<-list(enabled=TRUE,feature_names=names,prior_variance=.7,discount=1-1e-8)
    for(mode in c('keep','drop')) {
      constants<-owner$model_audit_gaussian_constants(mode,max_iter=1L)
      constants$direct_regression<-direct
      r<-owner$ndlm_exact_build_registry(x,constants)
      testthat::expect_identical(r$hist_dim,as.integer(22+2*p))
      testthat::expect_equal(r$hist_obs_by_time$usgs[,r$idx_hist$beta],unname(x$X))
      testthat::expect_equal(r$C0[r$idx_hist$beta,r$idx_hist$beta],diag(.7,p))
      testthat::expect_equal(r$hist_G_list[[2]][r$idx_hist$zeta,r$idx_hist$psi],unname(x$X[2,]))
      for(h in 1:4) {
        spec<-r$lead_specs[[h]]
        testthat::expect_equal(spec$h_usgs[spec$idx_beta],unname(x$X_future[h,]))
        testthat::expect_identical(length(spec$idx_transfer),if(mode=='keep')p+1L else 0L)
        testthat::expect_equal(r$forecast_G[[h]][spec$idx_beta,r$idx_hist$beta],diag(p))
      }
    }
    constants<-owner$ndlm_univar_theory_constants();constants$direct_regression<-direct
    r<-owner$ndlm_univar_build_model_sequences(x,constants)
    testthat::expect_identical(r$p_total,as.integer(8+2*p))
    testthat::expect_equal(r$F_hist[,8:(7+p)],unname(x$X))
    testthat::expect_equal(r$F_future[,8:(7+p)],unname(x$X_future))
  }
})
