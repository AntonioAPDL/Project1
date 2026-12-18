#!/usr/bin/env Rscript
# One bounded review of saved diagnostic inputs. Never executes model fitting.
a <- commandArgs(TRUE);stopifnot(length(a)==2L)
repo <- normalizePath(a[1],mustWork=TRUE);runtime <- normalizePath(a[2],mustWork=TRUE)
manifest <- jsonlite::read_json(file.path(runtime,"manifest.json"),simplifyVector=FALSE)
need <- function(ok,msg)if(!isTRUE(ok))stop(msg,call.=FALSE)
checked <- function(r) {
  need(file.exists(r$path) && file.info(r$path)$size==r$bytes &&
    identical(digest::digest(file=r$path,algo="sha256"),r$sha256),"Changed review dependency")
  r$path
}
need(identical(manifest$kind,"bounded_component_prior_review_v1") && manifest$draws==4096L &&
  identical(unlist(manifest$lambda_grid),c(.95,.97,.99)) &&
  identical(manifest$fitting_authorized,FALSE) && identical(manifest$calibration_agreed,FALSE),
  "Unexpected review scope")
for(r in manifest$code)checked(r)
adopted <- jsonlite::read_json(checked(manifest$adopted_source_scope),simplifyVector=FALSE)
need(identical(adopted$source_adopted,TRUE),"Require adopted source scope")
x <- readRDS(checked(manifest$saved_diagnostic_input))
need(identical(x$view$effective_history_start,"2010-01-01") &&
  identical(x$view$origin,"2021-01-23") && nrow(x$view$features$X_history)==4041L,
  "Only the saved 2010 diagnostic subset is allowed")
out <- file.path(runtime,"results");need(!file.exists(out),"Preserve prior results");dir.create(out)
keys <- names(Sys.getenv())
Sys.unsetenv(keys[grepl("^(NDLM_|UNIV_|DISC_|CALIBRATION_|DIRECT_REGRESSION_|QUANTILE_|MODEL_AUDIT_|UNIFIED_)",keys)])
Sys.setenv(CALIBRATION_CODE_ROOT=repo)
for(p in c("R/calibration/prior_review.R","R/calibration/prior_controls.R",
  "R/calibration/shared_model_inputs.R","R/calibration/shared_gaussian_consumer.R",
  "R/model_audit/quantile_math_v3.R"))source(file.path(repo,p))
set.seed(manifest$seed)
X <- x$view$features$X_future
need(identical(dim(X),c(28L,2L)) && identical(colnames(X),c("PPT","SOIL")),"P0 design required")
y <- x$view$observations$log1p_cms[,"gauge"]
consecutive <- is.finite(head(y,-1L)) & is.finite(tail(y,-1L))
delta <- diff(y)[consecutive]
increment_width <- stats::median(abs(delta))
need(is.finite(increment_width) && increment_width>0,"Positive observed daily-change proxy required")
inputs <- list();anchors <- list();registries <- list()
direct <- list(enabled=TRUE,feature_names=colnames(X),prior_variance=.7,discount=1-1e-8)
owner <- shared_gaussian_owner(repo)
shared_gaussian_environment(repo,function() {
  for(v in c("N-U-T1","N-M-T1")) {
    inputs[[v]] <<- shared_model_inputs(x$view,x$products,v,direct,repo)
    const <- if(v=="N-U-T1")owner$ndlm_univar_theory_constants(manifest$seed)else
      owner$ndlm_theory_constants(manifest$seed)
    const$lambda <- .97;const$direct_regression <- direct
    const$forecast_transfer_mode <- "keep";const$transfer_active_forecast_window <- TRUE
    # Control names are examples; actual model registries are constructed, not fitted.
    for(k in c("df_t","df_s1","df_s2","df_s67","df_trans","df_covs","df_discrep"))
      if(k %in% names(const))const[[k]] <- .9999
    model <- if(v=="N-U-T1")owner$ndlm_univar_build_model_sequences(inputs[[v]],const)else
      owner$ndlm_exact_build_registry(inputs[[v]],const)
    spec <- model$state_specification$history
    C <- if(v=="N-U-T1")model$C0_star else model$C0
    anchors[[v]] <<- list(zeta_variance=unname(C[spec$idx_zeta,spec$idx_zeta]),
      psi_variance=unname(diag(C)[spec$idx_psi]),direct_variance=unname(diag(C)[spec$idx_beta]),
      covariance_units=if(v=="N-U-T1")"conditional_on_common_sigma2"else"analysis_state_covariance")
    if(v=="N-M-T1")registries[[v]] <<- list(history_dimension=model$hist_dim,
      forecast_dimensions=vapply(model$lead_specs,`[[`,0L,"state_dim"),
      discrepancy_discount_product=.9999*.9999)
  }
})
Ymulti <- t(x$view$observations$log1p_cms[,c("gauge","glofas","nwm")])
for(route in c("U","drop","keep"))anchors[[route]] <- cpr_quantile_state_anchor(repo,route,
  if(route=="U")matrix(y,1L)else Ymulti)
designs <- lapply(unlist(manifest$lambda_grid),function(lambda) {
  Xh <- x$view$features$X_history;filtered <- Xh
  for(t in 2:nrow(filtered))filtered[t,] <- lambda*filtered[t-1L,]+Xh[t,]
  joint <- scale(cbind(Xh,filtered))
  list(lambda=lambda,correlation=unname(stats::cor(joint)),
    standardized_design_condition_number=kappa(joint,exact=TRUE),
    interpretation="Constant-coefficient historical design only; not a dynamic-model identifiability proof")
})
rows <- list();leadrows <- list();i <- 0L
profiles <- c("legacy_reference","unit_mean_example","training_increment_width_example")
variants <- c("N-U-T1","N-M-T0","N-M-T1","AL-U-T1","AL-M-T0","AL-M-T1",
              "exAL-U-T1","exAL-M-T0","exAL-M-T1")
for(profile in profiles)for(v in variants)for(p0 in if(startsWith(v,"N-")) .5 else c(.05,.5,.95)) {
  case_seed <- as.integer(manifest$seed+100L*match(v,variants)+round(100*p0))
  set.seed(case_seed)
  family <- sub("-.*$","",v);single <- grepl("-U-",v);keep <- !grepl("-T0$",v)
  route <- if(single)"U"else if(keep)"keep"else"drop"
  anchor <- if(family=="N")anchors[[if(single)"N-U-T1"else"N-M-T1"]]else anchors[[route]]
  mean_scale <- if(profile=="training_increment_width_example")increment_width/cpr_al_iqr(p0)else 1
  if(family=="N") {
    target_var <- if(profile=="training_increment_width_example")
      (increment_width/(stats::qnorm(.75)-stats::qnorm(.25)))^2 else 1
    if(single) {
      n0 <- 20;S0 <- if(profile=="training_increment_width_example")target_var*(n0-2)/n0 else 1
      effective <- withr::with_envvar(c(NDLM_UNIV_N0=as.character(n0),NDLM_UNIV_S0=format(S0,digits=17)),
        calibration_gaussian_prior_apply(list(n0=n0,S0=S0),v))
      shape <- effective$n0/2;scale <- effective$n0*effective$S0/2
    }else {
      aa <- if(profile=="legacy_reference")2 else 3
      bb <- if(profile=="legacy_reference")2 else 2*target_var
      effective <- withr::with_envvar(c(NDLM_A_SIGMA=as.character(aa),NDLM_B_SIGMA=format(bb,digits=17)),
        calibration_gaussian_prior_apply(list(),v))
      shape <- effective$a_sigma;scale <- effective$b_sigma
    }
    gamma <- rep(0,manifest$draws)
  }else {
    env <- c(DISC_GAMSIG_PRIOR_SIGMA_MEAN=format(mean_scale,digits=17),
      DISC_GAMSIG_PRIOR_SIGMA_VARIANCE=format(if(profile=="legacy_reference")1e10 else mean_scale^2,digits=17))
    if(family=="exAL" && profile!="legacy_reference")env <- c(env,
      DISC_GAMSIG_PRIOR_GAMMA_LOCATION="0",DISC_GAMSIG_PRIOR_GAMMA_SCALE="1",DISC_GAMSIG_PRIOR_GAMMA_DF="5")
    effective <- withr::with_envvar(env,calibration_quantile_prior_apply(matrix(NA_real_,1,2),
      matrix(NA_real_,1,3),v))
    shape <- effective$PriorSigma[1,1];scale <- effective$PriorSigma[1,2]
    gp <- effective$PriorGamma[1,]
    gamma <- if(family=="exAL")cpr_truncated_t(manifest$draws,qm3_support(p0),gp[1],gp[2],gp[3])else
      rep(0,manifest$draws)
  }
  sigma <- 1/stats::rgamma(manifest$draws,shape=shape,rate=scale)
  for(lambda in unlist(manifest$lambda_grid)) {
    # Common coefficient/noise innovations across lambda prevent simulation
    # noise from masquerading as a persistence effect. These are not fitted draws.
    set.seed(case_seed+10000L)
    i <- i+1L
    baseline <- if(family=="N")mean(y,na.rm=TRUE)else unname(stats::quantile(y,p0,na.rm=TRUE))
    result <- cpr_predictive_summaries(X,lambda,anchor,sigma,gamma,p0,family,
      direct_variance=.7,baseline=baseline,keep_transfer=keep)
    z <- result$per_lead
    id <- paste(profile,v,format(p0),lambda,sep="/")
    rows[[i]] <- data.frame(id=id,profile=profile,variant=v,p0=p0,lambda=lambda,
      sigma_random_variable=if(family=="N")"observation_variance"else"AL_exAL_scale",
      inverse_gamma_shape=shape,inverse_gamma_scale=scale,prior_mean=scale/(shape-1),
      prior_variance=if(shape>2)scale^2/(shape-1)^2/(shape-2)else NA_real_,
      variance_finite=shape>2,baseline=baseline,psi_variance=anchor$psi_variance[1],
      direct_width90_day28=z$direct_width90[28],transfer_width90_day28=z$transfer_width90[28],
      residual_width90_day28=z$residual_width90[28],
      component_predictive_q05_day28=z$predictive_q05[28],component_predictive_q95_day28=z$predictive_q95[28],
      mean_negative_log_fraction=mean(z$negative_log_fraction),
      mean_inverse_overflow_fraction=mean(z$inverse_overflow_fraction))
    leadrows[[i]] <- cbind(id=id,z)
  }
}
summary <- do.call(rbind,rows);per_lead <- do.call(rbind,leadrows)
utils::write.csv(summary,file.path(out,"summary.csv"),row.names=FALSE)
utils::write.csv(per_lead,file.path(out,"per_lead.csv"),row.names=FALSE)
jsonlite::write_json(list(status="COMPONENT_PRIOR_REVIEW_COMPLETE",history_start="2010-01-01",
  origin="2021-01-23",history_rows=4041,draws=manifest$draws,seed=manifest$seed,
  scenario_count=nrow(summary),training_gauge_IQR=stats::IQR(y,na.rm=TRUE),
  training_consecutive_day_median_absolute_change=increment_width,
  increment_proxy_definition="median absolute log1p-discharge change on consecutive observed gauge days",
  increment_proxy_is_residual_estimate=FALSE,training_gauge_mean=mean(y,na.rm=TRUE),
  training_gauge_range=range(y,na.rm=TRUE),quantile_anchors=anchors[c("U","drop","keep")],
  gaussian_anchors=anchors[c("N-U-T1","N-M-T1")],registries=registries,historical_designs=designs,
  limitations=c("Conditional direct/transfer plus likelihood component illustration with fixed coefficients",
    "Not a full initial-state prior predictive, fitted posterior forecast, selected empirical prior or calibration score",
    "No process innovations, learned W_T, posterior state or future gauge outcomes used",
    "Training-scaled example uses AL gamma=0 IQR as a scale reference, not an exAL width identity",
    "Samples describe central/finite quantiles; finite Monte Carlo does not establish tail moments"),
  numeric_priors_selected=FALSE,calibration_agreed=FALSE,full_history_fitting=FALSE,
  model_fits_started=0,assessment_outcomes_read=FALSE,source_values_changed=FALSE),
  file.path(out,"report.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA,na="null")
cat("COMPONENT_PRIOR_REVIEW_COMPLETE",nrow(summary),"scenarios; zero fits\n")
