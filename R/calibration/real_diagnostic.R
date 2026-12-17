# Explicitly authorized, bounded numerical diagnostics. No source adoption,
# parameter search, scientific calibration or replacement of reference fits.
qd_need <- function(ok, msg) if (!isTRUE(ok)) stop(msg, call. = FALSE)
qd_ref <- function(path) list(path = normalizePath(path, mustWork = TRUE),
  bytes = unname(file.info(path)$size), sha256 = digest::digest(file = path, algo = "sha256"))
qd_checked <- function(ref) {
  actual <- qd_ref(ref$path)
  qd_need(identical(actual$path, ref$path) && actual$bytes == ref$bytes &&
    identical(actual$sha256, ref$sha256), "Diagnostic reference changed")
  actual$path
}
qd_read <- function(path) jsonlite::read_json(path, simplifyVector = FALSE)

qd_observed_campaign <- function(x) isTRUE(x$kind %in% c("approved_quantile_iteration_diagnostic_v2",
  "approved_quantile_cap_extension_v3", "approved_quantile_covariance_diagnostic_v4"))
qd_extension_campaign <- function(x) identical(x$kind,"approved_quantile_cap_extension_v3")
qd_covariance_campaign <- function(x) identical(x$kind,"approved_quantile_covariance_diagnostic_v4")
qd_validate_campaign <- function(x) {
  covariance <- qd_covariance_campaign(x)
  if(covariance) {
    qd_need(identical(x$expansion_authorized,FALSE) && x$max_iter==600 &&
      identical(vapply(x$jobs,`[[`,"","id"),c("AL-M-T0.q50","exAL-M-T1.q95")) &&
      identical(vapply(x$jobs,`[[`,"","variant"),c("AL-M-T0","exAL-M-T1")) &&
      identical(vapply(x$jobs,`[[`,0,"probability"),c(.5,.95)) &&
      x$route_caps[["AL-M-T0"]]==400 && x$route_caps[["exAL-M-T1"]]==600,
      "Only the two declared covariance diagnostics are authorized")
    qd_checked(x$spatial_handoff)
  }
  observed <- qd_observed_campaign(x)
  extension <- qd_extension_campaign(x)
  if(extension) {
    qd_need(x$max_iter==600 && identical(x$expansion_authorized,FALSE) &&
      identical(names(x$route_caps),c("exAL-U-T1","exAL-M-T1")) &&
      x$route_caps[["exAL-U-T1"]]==400 && x$route_caps[["exAL-M-T1"]]==600 &&
      length(x$jobs)==2L && identical(vapply(x$jobs,`[[`,"","id"),
        c("exAL-U-T1.q05","exAL-M-T1.q05")) &&
      all(vapply(x$jobs,function(j) j$probability==.05 &&
        identical(j$id,paste0(j$variant,".q05")),FALSE)),
      "Only the two declared cap extensions are authorized")
  }
  if(observed)qd_need(identical(x$iteration_observability_approved,TRUE) &&
    identical(x$one_sweep_witness_approved,TRUE),"Explicit iteration diagnostic scope required")
  qd_need((identical(x$kind, "approved_bounded_real_diagnostic_v1") || observed) &&
    identical(x$diagnostic_only_archive_use_approved, TRUE) &&
    identical(x$structured_exact_candidate_approved, TRUE), "Explicit diagnostic approvals required")
  for (key in c("source_adopted", "calibration_agreed", "reference_replacement", "full_history_fitting"))
    qd_need(identical(x[[key]], FALSE), paste("Unsupported diagnostic scope:", key))
  qd_need(identical(x$history_start, "2010-01-01") && identical(x$origin, "2021-01-23") &&
    x$history_rows == 4041 && x$max_iter >= 10 && x$max_iter <= (if(extension || covariance)600 else if(observed)300 else 200) &&
    x$n_draws >= 64 && x$n_draws <= 512, "Diagnostic calendar or limits differ")
  qd_need(identical(x$feature_recipe, "ppt_soil") && x$lambda == .97 &&
    x$discount == .9999 && x$c == 1 && x$epsilon == 365,
    "Only the declared diagnostic constants are implemented")
  invisible(x)
}

qd_load <- function(repo) {
  source(file.path(repo, "R/calibration/precalibration_producer.R"), local = parent.frame())
  for (name in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R", "shared_model_inputs.R",
    "shared_gaussian_consumer.R", "shared_quantile_consumer.R", "compact_outputs.R",
    "driver_adapters.R", "finalize_forecast.R", "producer_handoff.R", "completed_input_diagnostic.R"))
    sys.source(file.path(repo, "R/calibration", name), parent.frame())
}

qd_direct <- function() list(enabled = TRUE, feature_names = c("PPT", "SOIL"),
  prior_variance = .7, discount = .9999, univariate_quantile_forecast_rule = "historical_discount")

qd_prepare <- function(repo, runtime) {
  campaign <- qd_read(file.path(runtime, "campaign.json")); qd_validate_campaign(campaign)
  qd_checked(campaign$input_release)
  reader <- completed_input_diagnostic(campaign$input_release$path, repo)
  x <- reader$view(campaign$origin, diagnostic_start = campaign$history_start)
  if(qd_covariance_campaign(campaign)) {
    source(file.path(repo,"R/calibration/glofas_spatial_input_preparation.R"),local=TRUE)
    geo <- glofas_spatial_input_preparation(qd_checked(campaign$spatial_handoff),repo)
    full <- geo$view(campaign$origin)
    h <- full$view$physical$history
    h <- h[h$date>=campaign$history_start,,drop=FALSE]
    # Recompute antecedents, feature transforms and scaling on the diagnostic
    # history. Slicing already scaled 1993 features would change the experiment.
    builder <- new.env(parent=globalenv())
    source(file.path(repo,"R/calibration/shared_inputs_v2.R"),local=builder)
    prepared <- builder$shared_inputs_prepare_mean_v3(h,reader$weather_summary(campaign$origin),
      campaign$origin,diagnostic_start=campaign$history_start,recipe="ppt_soil",precip_transform="log1p")
    scope <- full$glofas_spatial_preparation
    meta <- reader$release$origins[[campaign$origin]]$hydrological_sources
    products <- shared_inputs_attach_products_v2(prepared,
      utils::read.csv(qd_checked(meta$nwm$forecast)),utils::read.csv(qd_checked(scope$forecast)))
    x <- list(view=prepared,products=products,source_release=full$source_release,
      glofas_spatial_preparation=scope,scientific_sources_accepted=FALSE,fitting_authorized=FALSE)
  }
  qd_need(!x$view$synthetic_fixture && length(x$view$calendar$state_dates) == 4041L &&
    !x$scientific_sources_accepted && !x$fitting_authorized, "Unexpected real diagnostic input")
  input_path <- file.path(runtime, "input.rds")
  qd_need(!file.exists(input_path), "Prepared input already exists")
  saveRDS(x, input_path, compress = "gzip")
  variants <- if(qd_covariance_campaign(campaign))vapply(campaign$jobs,`[[`,"","variant")else calibration_models()
  for (variant in variants) {
    mapped <- reader$map(x, variant, qd_direct())
    if(qd_covariance_campaign(campaign))
      mapped$binding$glofas_spatial_preparation <- x$glofas_spatial_preparation
    mapped$legacy_frame$shared_input_binding <- mapped$binding
    out <- file.path(runtime, "inputs", variant); dir.create(out, recursive = TRUE)
    mapped$legacy_frame$design$mode <- "real_diagnostic_shared_input_contract_v2"
    saveRDS(list(kind = "shared_quantile_real_diagnostic_input_v1", synthetic_fixture = FALSE,
      legacy_frame = mapped$legacy_frame, input_binding = mapped$binding),
      file.path(out, "shared_quantile_input.rds"), compress = "gzip")
    utils::write.csv(data.frame(date = c(mapped$binding$state_dates, mapped$binding$forecast_dates),
      rbind(mapped$X, mapped$X_future)), file.path(out, "features.csv"), row.names = FALSE)
    # Only parameters and the identity-bound shared frame are consumed. Other
    # legacy input names are not fabricated as synthetic or climate observations.
    writeLines(c("site_code=11160500", "start_forecast='2021-01-24'", "percentiles=c(.15,.85)",
      "KK=28", "k_syy=100", "harmonics=c(1,2,1/6.8333333)", "v_vs=100", "sig.init=1",
      "gam.init=0", "tol=.0015", "n.IS=256", "n.samp=256", "k_step_ahead=28",
      "dqlm.ind=FALSE", "fix.sigma=FALSE", "fix.gamma=FALSE"), file.path(out, "parameters.txt"))
    manifest <- list(kind = "real_numerical_diagnostic_driver_v1", synthetic_fixture = FALSE,
      origin = campaign$origin, history_rows = 4041L, variant = variant,
      campaign = qd_ref(file.path(runtime, "campaign.json")), prepared_input = qd_ref(input_path),
      input_binding = mapped$binding, binding_sha256 = digest::digest(mapped$binding, algo = "sha256"),
      files = setNames(lapply(c("parameters.txt", "shared_quantile_input.rds", "features.csv"),
        function(n) qd_ref(file.path(out, n))), c("parameters.txt", "shared_quantile_input.rds", "features.csv")))
    jsonlite::write_json(manifest, file.path(out, "driver_manifest.json"), auto_unbox = TRUE,
      pretty = TRUE, digits = NA, null = "null")
  }
  invisible(TRUE)
}

qd_quantile <- function(repo, runtime, variant, probability, out) {
  fixture <- file.path(runtime, "inputs", variant)
  route <- if (grepl("-U-T1$", variant)) "U" else if (grepl("-M-T0$", variant)) "drop" else "keep"
  family <- if (startsWith(variant, "AL-")) "al" else "exal"
  manifest <- file.path(fixture, "driver_manifest.json")
  context <- qd_driver_context(manifest, fixture, route, family, probability)
  campaign <- context$configuration
  old_env <- Sys.getenv(); old_wd <- getwd()
  on.exit({setwd(old_wd); Sys.unsetenv(setdiff(names(Sys.getenv()), names(old_env)))
    do.call(Sys.setenv, as.list(old_env))}, add = TRUE)
  setwd(repo)
  Sys.setenv(MODEL_REAL_DIAGNOSTIC_MANIFEST = normalizePath(manifest),
    SHARED_QUANTILE_INPUT_RDS = normalizePath(file.path(fixture, "shared_quantile_input.rds")),
    SHARED_QUANTILE_MASK_MODE = "exact_observed", MODEL_AUDIT_CAPTURE_MODE = "full",
    CALIBRATION_CODE_ROOT = repo, SHARED_QUANTILE_FACTOR_ORDERS = "8,16,32,64,128,256",
    SHARED_QUANTILE_FACTOR_TOLERANCE = "1e-7", UNIV_LAMBDA = ".97", DISC_W_LAMBDA = ".97",
    DISC_W_C_FACTOR = "1", DISC_W_FORECAST_COV_EPSILON = "365", UNIV_USE_COVARIATES = "true",
    DIRECT_REGRESSION_ENABLED = "true", DIRECT_REGRESSION_FEATURES = "PPT,SOIL",
    DIRECT_REGRESSION_PRIOR_VARIANCE = ".7", DIRECT_REGRESSION_DISCOUNT = ".9999",
    DIRECT_REGRESSION_U_FORECAST_RULE = "historical_discount")
  if(qd_covariance_campaign(campaign))Sys.setenv(QUANTILE_FORECAST_COVARIANCE_METHOD="iw_coordinate",
    DISC_GAMSIG_STATE_BLEND_ALPHA="1",DISC_GAMSIG_COV_BLEND_ALPHA="1",
    DISC_GAMSIG_STATE_GUARD_ENABLED="FALSE",DISC_GAMSIG_OBJECTIVE_GUARD_ENABLED="FALSE")
  owner <- new.env(parent = globalenv()); captures <- new.env(parent = emptyenv())
  observed <- qd_observed_campaign(campaign)
  Sys.setenv(QUANTILE_ITERATION_MONITOR=if(observed)"true"else"false")
  if(observed) {
    Sys.setenv(QUANTILE_ITERATION_POLICY=qd_checked(campaign$iteration_policy),
      QUANTILE_ITERATION_CHECKPOINTS="150,200,300",
      MODEL_AUDIT_NATIVE_BUILD_KEY=digest::digest(out,algo="sha256",serialize=FALSE))
    owner$.iteration_predict<-function(frame)qd_predict_capture(list(
      new.theta.out=get("new.theta.out",frame),new.gamsig.out=get("new.gamsig.out",frame),
      local_scope=list(univ_covariate_state=get0("univ_covariate_state",frame,inherits=TRUE))),
      owner,variant,probability,as.integer(campaign$n_draws))
  }
  adapter_args <- c(route, family, "fit", normalizePath(fixture), out, as.character(probability),
    if(qd_extension_campaign(campaign) || qd_covariance_campaign(campaign))qd_checked(campaign$route_policies[[variant]])else
      file.path(runtime, "quantile_policy.json"), "structured_ig")
  owner$commandArgs <- function(trailingOnly = FALSE) if (trailingOnly) adapter_args else base::commandArgs(FALSE)
  capture_path <- function(path) is.character(path) && length(path) == 1L &&
    identical(dirname(normalizePath(path, mustWork = FALSE)), normalizePath(out, mustWork = FALSE)) &&
    basename(path) %in% c("initialization.rds", "loop_exit.rds")
  owner$saveRDS <- function(object, file = "", ...) {
    if (capture_path(file)) {assign(basename(file), object, captures); return(invisible(NULL))}
    base::saveRDS(object, file, ...)
  }
  owner$readRDS <- function(file, ...) {
    if (capture_path(file)) {
      qd_need(exists(basename(file), captures, inherits = FALSE), "Missing actual diagnostic capture")
      return(get(basename(file), captures))
    }
    base::readRDS(file, ...)
  }
  base::source(file.path(repo, "scripts/run_quantile_audit_integration.R"), local = owner)
  report <- qd_read(file.path(out, "evidence.json"))
  qd_need(length(report$rows) > 0 && all(vapply(report$rows, function(x) identical(x$status, "pass"), FALSE)),
    "Quantile diagnostic did not complete; retained failure evidence")
  cap <- get("loop_exit.rds", captures); scope <- cap$local_scope; theta <- cap$new.theta.out
  qd_need(identical(scope$shared_input_binding, context$input_binding) && cap$iter <= campaign$max_iter,
    "Actual quantile input or iteration limit differs")
  if(qd_extension_campaign(campaign))qd_need(cap$iter<=campaign$route_caps[[variant]] &&
    probability==.05,"Actual extension route or cap differs")
  predictive <- qd_predict_capture(cap,owner,variant,probability,as.integer(campaign$n_draws))
  actual <- if (route == "U") scope$univ_covariate_state else theta$direct_regression_metadata
  witness<-if(observed)qd_read(file.path(out,"witness.json"))else NULL
  numerical_ok<-if(observed)isTRUE(owner$e$.qim_monitor$finished) &&
    isTRUE(witness$scaled_map_screen) && isTRUE(witness$theta_update) && !isTRUE(witness$frozen)else identical(cap$FLAG,FALSE)
  covariance_coordinate <- NULL
  if(qd_covariance_campaign(campaign)) {
    update <- owner$e$qcov_driver_update(theta,scope$GG_list,scope$cur.covs_list,
      scope$cur_cov_concentration,scope$epsilon,scope$c_factor,route=="keep",scope$ppx,1,1)
    error <- max(vapply(seq_along(update$means),function(j)
      max(abs(update$means[[j]]-cap$new.covs_list[[j]])),0))
    qd_need(is.finite(error) && error<=1e-10,"Final covariance coordinate recomputation differs")
    covariance_coordinate <- c(update$metadata,list(recomputation_maximum_error=error,
      recomputation_passed=TRUE))
  }
  list(kind = "real_diagnostic_forecast_worker_v1", variant = variant, probability = probability,
    covariance_coordinate=covariance_coordinate,
    forecast_log1p = predictive, binding = context$input_binding,
    endpoint_summaries = list(mean = as.numeric(theta$sm[, ncol(theta$sm)]),
      covariance = theta$sC[, , dim(theta$sC)[3]], sigma_mean = as.numeric(cap$new.gamsig.out$E.sigma),
      gamma_mean = as.numeric(cap$new.gamsig.out$E.gam)),
    model_specification = calibration_model_specification(actual), actual_controls = pc_controls(scope),
    numerical_status = if(observed){if(numerical_ok)"scaled_map_and_witness_checks_satisfied"else"scaled_map_or_witness_unresolved"}else
      if (identical(cap$FLAG, FALSE)) "legacy_criteria_satisfied" else "iteration_cap",
    converged = numerical_ok, iterations = cap$iter,
    legacy_current_satisfied=if(observed)owner$e$.qim_monitor$last$legacy_current else identical(cap$FLAG,FALSE),
    stopping_diagnostics = scope[intersect(names(scope), c("crit_ELBO", "crit_state_norm_sq", "crit_sigma_exp",
      "crit_gamma_exp", "conv.check", "crit.elbo", "tol1", "tol2", "gamsig_update_iters"))],
    factor_quadrature_accepted = all(vapply(cap$new.gamsig.out$factors,
      function(f) isTRUE(f$payload$converged), FALSE)),
    iteration_observability = if(observed)list(
      metrics=qd_ref(file.path(out,"iteration_metrics.jsonl")),
      witness=qd_ref(file.path(out,"witness.json")),
      objective_classification="legacy_augmented_objective_with_native_state_proxy",
      stopping_rule_changed=TRUE,policy=campaign$iteration_policy,
      first_legacy_satisfied=owner$e$.qim_monitor$first_legacy_satisfied)else NULL,
    factor_ids = vapply(cap$new.gamsig.out$factors, function(f) f$factor_id, ""),
    factor_counts = vapply(cap$new.gamsig.out$factors, function(f) f$payload$statistics$N, 0),
    warnings = owner$warnings_seen, historical_draws_saved = FALSE, source_adopted = FALSE,
    calibration_agreed = FALSE, production_fitting_qualified = FALSE, exact_restart = FALSE)
}


qd_predict_capture <- function(cap,owner,variant,probability,n) {
  result<-list(capture=cap,owner=owner,variant=variant,probability=probability)
  location<-shared_quantile_location_draws(result,n_draws=n,seed=4811L+round(probability*100))
  draws<-owner$e$qfe_draw(cap$new.gamsig.out$factors[[1L]],n)
  set.seed(5831L+round(probability*100));predictive<-location
  for(h in 1:28)for(i in seq_len(n))predictive[i,h]<-exdqlm::rexal(1L,probability,
    location[i,h],draws$sigma[i],draws$gamma[i])
  qd_need(all(is.finite(predictive)),"Nonfinite predictive draws")
  predictive
}

qd_driver_context <- function(path, fixture, route, family, probability) {
  context <- qd_read(path)
  qd_need(identical(context$kind, "real_numerical_diagnostic_driver_v1") &&
    identical(context$synthetic_fixture, FALSE) && identical(context$origin, "2021-01-23") &&
    context$history_rows == 4041, "Require the bounded real-data driver manifest")
  qd_need(identical(normalizePath(dirname(path)), normalizePath(fixture)), "Driver directory changed")
  campaign <- qd_read(qd_checked(context$campaign)); qd_validate_campaign(campaign)
  qd_checked(campaign$quantile_policy)
  if(qd_observed_campaign(campaign))qd_checked(campaign$iteration_policy)
  if(qd_extension_campaign(campaign)) {
    qd_need(context$variant %in% names(campaign$route_caps) && probability==.05,
      "Unregistered extension constituent")
    qd_checked(campaign$route_policies[[context$variant]])
  }
  if(qd_covariance_campaign(campaign)) {
    eligible <- Filter(function(j)identical(j$variant,context$variant) && j$probability==probability,campaign$jobs)
    qd_need(length(eligible)==1L,"Unregistered covariance diagnostic constituent")
    qd_checked(campaign$route_policies[[context$variant]])
  }
  expected <- paste0(if (family == "al") "AL" else "exAL", "-",
    switch(route, U = "U-T1", drop = "M-T0", keep = "M-T1"))
  qd_need(identical(context$variant, expected) && probability %in% cco_probabilities,
    "Driver route/family/probability differs")
  qd_checked(context$prepared_input)
  invisible(lapply(context$files, qd_checked))
  actual_input <- readRDS(context$files[["shared_quantile_input.rds"]]$path)
  qd_need(identical(actual_input$kind, "shared_quantile_real_diagnostic_input_v1") &&
    identical(actual_input$synthetic_fixture, FALSE) &&
    identical(digest::digest(actual_input$input_binding, algo = "sha256"), context$binding_sha256),
    "Real diagnostic binding identity differs")
  context$input_binding <- actual_input$input_binding
  binding <- context$input_binding
  qd_need(identical(binding$synthetic_fixture, FALSE) &&
    identical(binding$historical_availability_qualified, FALSE) &&
    identical(binding$production_fitting_authorized, FALSE), "Diagnostic input was promoted")
  if(qd_covariance_campaign(campaign)) {
    scope <- binding$glofas_spatial_preparation
    handoff <- qd_read(qd_checked(campaign$spatial_handoff))
    qd_need(identical(scope$paired_inputs_sha256,handoff$paired_inputs$sha256) &&
      identical(unlist(scope$selected_cell),c(37.05,-122.15)),"Covariance diagnostic spatial binding differs")
  }
  context$configuration <- campaign
  context$manifest_path <- normalizePath(path)
  context
}

qd_factor_guard <- function(history_rows, route, context) {
  qd_need(history_rows == context$history_rows && history_rows == 4041 &&
    identical(Sys.getenv("QUANTILE_FACTOR_SCOPE"), "diagnostic_real") &&
    identical(Sys.getenv("MODEL_REAL_DIAGNOSTIC_MANIFEST"), context$manifest_path) &&
    identical(Sys.getenv(if (route == "U") "UNIV_USE_PREV" else "DISC_USE_PREV"), "FALSE"),
    "Real diagnostic factor scope differs")
  invisible(lapply(context$files, qd_checked))
  qd_checked(context$campaign)
  invisible(TRUE)
}

qd_gaussian <- function(repo, x, variant, campaign) {
  qd_validate_campaign(campaign)
  qd_need(variant %in% c("N-U-T1", "N-M-T0", "N-M-T1") && !x$view$synthetic_fixture,
    "Require the actual real-data Gaussian diagnostic")
  owner <- shared_gaussian_owner(repo)
  inputs <- shared_model_inputs(x$view, x$products, variant, qd_direct(), repo)
  qd_need(inputs$T == 4041L && identical(as.character(inputs$dates_hist[1]), campaign$history_start) &&
    identical(as.character(tail(inputs$dates_hist, 1)), campaign$origin), "Gaussian diagnostic dates differ")
  shared_gaussian_environment(repo, function() {
    single <- variant == "N-U-T1"
    constants <- if (single) owner$ndlm_univar_theory_constants(20261215L) else owner$ndlm_theory_constants(20261215L)
    for (k in c("df_t", "df_s1", "df_s2", "df_s67", "df_trans", "df_covs", "df_discrep"))
      if (k %in% names(constants)) constants[[k]] <- campaign$discount
    constants$lambda <- campaign$lambda; constants$direct_regression <- qd_direct()
    constants$n_draws <- as.integer(campaign$n_draws); constants$kalman_backend <- "cpp"
    if (single) {constants$n0 <- 20; constants$S0 <- 1; constants$horizon_cap <- 28L} else {
      constants$forecast_horizon_cap <- 28L
      constants$forecast_transfer_mode <- if (variant == "N-M-T0") "drop" else "keep"
      constants$transfer_active_forecast_window <- variant != "N-M-T0"
      constants$max_iter <- as.integer(campaign$max_iter); constants$min_total_iters <- 10L
      constants$forecast_iw_c_factor <- campaign$c; constants$forecast_iw_epsilon0 <- campaign$epsilon
    }
    warnings <- character()
    fit <- withCallingHandlers(if (single) owner$ndlm_univar_run_closed_form(inputs, constants) else
      owner$ndlm_exact_fit(inputs, constants), warning = function(w) {
        warnings <<- c(warnings, conditionMessage(w)); invokeRestart("muffleWarning")})
    pred <- calibration_gaussian_forecast(fit, variant, 20261316L,
      n_samp = as.integer(campaign$n_draws), repo_root = repo, support_policy = "clip_zero")
    theta <- fit$new_theta
    list(kind = "real_diagnostic_forecast_worker_v1", variant = variant, probability = NULL,
      forecast_matrix = pred$forecast_matrix, adapted = pred, binding = inputs$binding,
      endpoint_summaries = list(mean = as.numeric(tail(t(theta$sm), 1)),
        covariance = theta$sC[, , dim(theta$sC)[3]]),
      actual_controls = constants, numerical_status = if (single) "closed_form" else fit$convergence_reason,
      converged = if (single) TRUE else isTRUE(fit$converged), iterations = fit$iterations_completed,
      consistency = fit$state_factor_consistency, warnings = unique(warnings),
      historical_draws_saved = FALSE, source_adopted = FALSE, calibration_agreed = FALSE,
      production_fitting_qualified = FALSE, exact_restart = FALSE)
  })
}

# The adapter installs this only after validating the exact two-job manifest.
qd_covariance_guard <- function(history_rows, context) {
  qd_need(qd_covariance_campaign(context$configuration),"Require covariance diagnostic campaign")
  route <- if(context$variant=="AL-M-T0")"drop"else"keep"
  qd_factor_guard(history_rows,route,context)
  qd_validate_campaign(qd_read(qd_checked(context$campaign)))
  qd_need(identical(Sys.getenv("QUANTILE_FORECAST_COVARIANCE_METHOD"),"iw_coordinate"),
    "Require explicit IW coordinate diagnostic")
  TRUE
}
