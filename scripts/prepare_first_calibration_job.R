#!/usr/bin/env Rscript
# Fully specified proposal, not a production entry point or fitting permission.
a <- commandArgs(TRUE);stopifnot(length(a)==2L)
repo <- normalizePath(a[1],mustWork=TRUE);out <- a[2]
stopifnot(!file.exists(out),dir.exists(dirname(out)))
for(p in c("prior_review.R","residual_width_menu.R","prior_controls.R",
  "width_prior_controls.R","shared_gaussian_consumer.R"))source(file.path(repo,"R/calibration",p))
ref <- function(path)list(path=normalizePath(path,mustWork=TRUE),bytes=file.info(path)$size,
  sha256=digest::digest(file=path,algo="sha256"))
pointer <- jsonlite::read_json(file.path(repo,"config/current_study_input_release.json"),simplifyVector=FALSE)
actual_ref <- ref(pointer$release$path)
stopifnot(identical(actual_ref$path,pointer$release$path),actual_ref$bytes==pointer$release$bytes,
  identical(actual_ref$sha256,pointer$release$sha256),
  identical(pointer$source_adopted,TRUE),identical(pointer$fitting_authorized,FALSE))
valid <- system2("python3",c("-B",shQuote(file.path(repo,"scripts/adopt_study_input_scope.py")),
  "--validate-release",shQuote(pointer$release$path)),stdout=TRUE,stderr=TRUE)
stopifnot(is.null(attr(valid,"status")))
prior <- calibration_width_prior_controls(.5,"N-M-T1")
environment <- c(prior$environment,CALIBRATION_INPUT_SPEC="PROPOSED_FIRST_JOB_ONLY",
  NDLM_LAMBDA="0.97",NDLM_DF_T="0.9999",NDLM_DF_S1="0.9999",NDLM_DF_S2="0.9999",
  NDLM_DF_S67="0.9999",NDLM_DF_DISCREP="0.99999999",NDLM_DF_TRANS="0.99999999",
  NDLM_DF_COVS="0.99999999",NDLM_FORECAST_TRANSFER_MODE="keep",NDLM_FORECAST_HORIZON_CAP="28",
  NDLM_FORECAST_IW_C_FACTOR="1",NDLM_FORECAST_IW_EPSILON0="365",NDLM_FORECAST_IW_DOF_OFFSET="4",
  NDLM_FORECAST_IW_SCALE_MULT="1",NDLM_FORECAST_IW_JITTER="1e-8",NDLM_KALMAN_BACKEND="cpp",
  NDLM_GAMSIG_MAX_ITER="500",NDLM_GAMSIG_MIN_TOTAL_ITERS="50",NDLM_GAMSIG_CONVERGENCE_TOL="1e-6",
  NDLM_GAMSIG_ELBO_TOL="1e-6",NDLM_GAMSIG_ELBO_REL_TOL="0.00025",NDLM_POSTERIOR_DRAWS="4",
  NDLM_SEASONAL_PERIOD="363.5854",NDLM_SEASONAL_HARMONICS=paste(sprintf("%.17g",c(1,2,1/6.8068493)),collapse=","),
  NDLM_COV_EIG_FLOOR="1e-8",NDLM_COV_EIG_CAP="1e8",NDLM_COV_DIAG_JITTER="1e-10",
  NDLM_SIGMA_UPPER_CAP="1e12",NDLM_SIGMA_UPDATE_DAMPING="1",NDLM_LATENT_VAR_CAP_MULT="1e4",
  NDLM_LATENT_VAR_CAP_ABS="1e8")
owner <- shared_gaussian_owner(repo)
constants <- shared_gaussian_environment(repo,function()withr::with_envvar(environment,
  owner$ndlm_theory_constants(20261218L)))
# The emitted request must reproduce the existing seasonal frequencies exactly.
stopifnot(identical(constants$harmonics,c(1,2,1/6.8068493)))
direct <- list(enabled=TRUE,feature_names=c("PPT","SOIL"),prior_variance=.7,discount=1-1e-8)
constants$direct_regression <- direct
stopifnot(constants$a_sigma==prior$parameters$shape,constants$b_sigma==prior$parameters$scale,
  constants$max_iter==500L,constants$forecast_iw_epsilon0==365,constants$n_draws==4L)
prior_record <- prior;prior_record$environment <- as.list(prior$environment)
proposal <- list(kind="first_calibration_job_proposal_v1",status="OWNER_APPROVAL_REQUIRED",executable=FALSE,
  source_release=pointer$release,adopted_input_pointer=ref(file.path(repo,"config/current_study_input_release.json")),
  variant="N-M-T1",origin="2021-01-23",planned_role="calibration",history_start="1993-01-01",
  expected_state_dates=10250L,gauge_last_observed_date="2021-01-22",input_recipe="ppt_soil",
  climate_pc1=FALSE,feature_scaling="history-only zscore",precipitation_transform="log1p",
  residual_width_controls=prior_record,requested_environment=as.list(environment),effective_constants=constants,
  discrepancy_effective_discount=constants$df_discrep*constants$df_t,
  harmonic_convention="exact existing c(1,2,1/6.8068493); no override or retuning",
  forecasting=list(horizon=28L,draws=2000L,resample=TRUE,seed=20261319L,support_policy="clip_zero",
    quantile_probabilities=c(.05,.2,.35,.5,.65,.8,.95),quantile_type=7L,
    transformation="expm1 draws, clip at zero, then physical-scale quantiles",
    save_forecast_replay=TRUE,save_historical_draw_cubes=FALSE,score_outcomes_in_first_job=FALSE),
  numerical_acceptance=list(require_native_convergence=TRUE,require_finite_forecasts=TRUE,
    require_positive_definite_forecast_covariances=TRUE,
    extra_sweep_sigma_relative_limit=2.5e-4,extra_sweep_covariance_relative_limit=2.5e-4,
    warnings="hold for review",iteration_limit="save compact failure diagnostics; no automatic retry",
    partial_objective_proxy_is_global_ELBO=FALSE),
  resource_limits=list(workers=1L,numerical_threads=1L,wall_seconds=28800L,address_space_GiB=8L,
    retained_MiB=64L,free_space_reserve_GiB=20L,wall_limit_is_ETA=FALSE),
  scope=list(fits=1L,additional_candidates=0L,automatic_retry=FALSE,
    automatically_authorizes_other_origins=FALSE,calibration_protocol_agreed=FALSE,
    numeric_priors_selected=FALSE,fitting_authorized=FALSE,article_changed=FALSE),
  required_after_approval="Implement bounded production entry point using these exact identities and controls; execute one job and stop",
  code=lapply(unique(c(vapply(attr(owner,"source_refs"),`[[`,"","path"),
    file.path(repo,c("R/calibration/width_prior_controls.R","R/calibration/residual_width_menu.R",
      "R/calibration/prior_review.R","R/calibration/shared_gaussian_consumer.R",
      "R/calibration/prior_controls.R","R/calibration/gaussian_forecast_replay.R",
      "scripts/prepare_first_calibration_job.R")))),ref))
jsonlite::write_json(proposal,out,auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
cat("OWNER_APPROVAL_REQUIRED: one fully specified Gaussian job; zero fits\n")
