width_control_repo <- normalizePath(testthat::test_path("..",".."))
for(p in c("prior_review.R","residual_width_menu.R","prior_controls.R",
  "width_prior_controls.R","shared_gaussian_consumer.R","gaussian_forecast_replay.R",
  "driver_adapters.R"))source(file.path(width_control_repo,"R/calibration",p))

testthat::test_that("width requests round trip through actual constructor controls", {
  owner <- shared_gaussian_owner(width_control_repo)
  keys <- names(Sys.getenv());keys <- keys[grepl("^(NDLM_|DISC_GAMSIG_PRIOR_|CALIBRATION_)",keys)]
  if(length(keys))withr::local_envvar(stats::setNames(rep(NA_character_,length(keys)),keys))
  withr::local_envvar(c(CALIBRATION_CODE_ROOT=width_control_repo,CALIBRATION_INPUT_SPEC="constructor_only_fixture"))
  variants <- calibration_models()
  for(w in c(.25,.5,1))for(v in variants)for(p in if(startsWith(v,"N-"))NA_real_ else c(.05,.2,.35,.5,.65,.8,.95)) {
    gamma <- if(startsWith(v,"exAL"))list(location=0,scale=1,df=5)else NULL
    request <- calibration_width_prior_controls(w,v,if(is.na(p))NULL else p,gamma)
    got <- withr::with_envvar(request$environment, {
      if(startsWith(v,"N-")) {
        const <- if(v=="N-U-T1")owner$ndlm_univar_theory_constants()else owner$ndlm_theory_constants()
        if(v=="N-U-T1")c(const$n0/2,const$n0*const$S0/2)else c(const$a_sigma,const$b_sigma)
      } else {
        n <- if(grepl("-U-",v))1L else 3L
        const <- calibration_quantile_prior_apply(matrix(NA_real_,n,2),matrix(NA_real_,n,3),v)
        testthat::expect_true(all(abs(const$PriorSigma[,1]-request$parameters$shape)<1e-12))
        testthat::expect_true(all(abs(const$PriorSigma[,2]-request$parameters$scale)<1e-12))
        if(startsWith(v,"exAL"))testthat::expect_equal(unname(const$PriorGamma[1,]),c(0,1,5))
        const$PriorSigma[1,]
      }
    })
    testthat::expect_equal(unname(got),c(request$parameters$shape,request$parameters$scale),tolerance=1e-12)
  }
})

testthat::test_that("ambiguous priors are refused and constructing requests does not alter the environment", {
  before <- Sys.getenv()
  calibration_width_prior_controls(.5,"N-M-T1")
  testthat::expect_identical(Sys.getenv(),before)
  testthat::expect_error(calibration_width_prior_controls(.3,"N-M-T1"),"menu")
  testthat::expect_error(calibration_width_prior_controls(.5,"exAL-M-T1",.5),"explicitly")
  testthat::expect_error(calibration_width_prior_controls(.5,"AL-M-T1",.5,list(location=0,scale=1,df=5)),"inactive|no active")
  testthat::expect_error(calibration_width_prior_controls(.5,"N-M-T1",.5),"no quantile")
})

testthat::test_that("forecast-only replay exactly reproduces Gaussian M predictions after serialization", {
  C <- matrix(c(.04,.015,.015,.09),2)
  theta <- list(internal_scale="log1p_cms",forecast_covariance_type="gaussian_covariance",
    sm=matrix(9,20,100),sC=array(9,c(20,20,100)),forecast_mean_draws_loglog1p=matrix(-999,4,2),
    sm_ens=list(matrix(c(.2,.3,.4,-.1),2)),sC_ens=list(array(rep(C,2),c(2,2,2))),
    forecast_gauge_loading=list(c(1,1),c(1,-1)),forecast_horizon=list(K_max=2L,K_overlap=2L))
  fit <- list(new_theta=theta,samp_theta=list("historical draw fixture"),samp_sigma=rep(1e6,4),
    variational_factors=list(observation_variance=list(shape=c(usgs=8),rate=c(usgs=.28))))
  for(v in c("N-M-T0","N-M-T1")) {
    replay <- calibration_gaussian_forecast_replay(fit,v)
    testthat::expect_null(replay$new_theta[["sm"]])
    testthat::expect_null(replay$new_theta[["sC"]])
    testthat::expect_lt(as.numeric(object.size(replay)),as.numeric(object.size(fit))/10)
    reloaded <- unserialize(serialize(replay,NULL))
    full <- calibration_gaussian_forecast(fit,v,317L,n_samp=2000L,resample=TRUE,repo_root=width_control_repo)
    compact <- calibration_gaussian_replay_forecast(reloaded,317L,2000L,"clip_zero",width_control_repo)
    testthat::expect_identical(full$forecast_matrix,compact$forecast_matrix)
    testthat::expect_identical(dim(compact$forecast_matrix),c(2000L,2L))
    testthat::expect_false(compact$adapter$forecast_draw_control$cache_used)
  }
  testthat::expect_error(calibration_gaussian_forecast_replay(fit,"N-U-T1"),"M only")
  fit$variational_factors <- NULL
  testthat::expect_error(calibration_gaussian_forecast_replay(fit,"N-M-T1"),"variance factor")
})
