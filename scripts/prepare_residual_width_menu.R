#!/usr/bin/env Rscript
# One adopted-origin readback plus the approved preparation of a prior menu.
# No fit, posterior update, verification outcome or model-selection score.
args <- commandArgs(TRUE)
stopifnot(length(args)==2L)
repo <- normalizePath(args[1],mustWork=TRUE);runtime <- normalizePath(args[2],mustWork=TRUE)
manifest <- jsonlite::read_json(file.path(runtime,"manifest.json"),simplifyVector=FALSE)
need <- function(ok,msg)if(!isTRUE(ok))stop(msg,call.=FALSE)
checked <- function(r) {
  need(file.exists(r$path) && file.info(r$path)$size==r$bytes &&
    identical(digest::digest(file=r$path,algo="sha256"),r$sha256),"Changed preparation dependency")
  r$path
}
need(identical(manifest$kind,"adopted_input_and_width_menu_preparation_v1") &&
  identical(manifest$fitting_authorized,FALSE) && identical(manifest$numeric_priors_selected,FALSE),
  "Unexpected preparation permission")
for(r in manifest$code)checked(r)
approval <- jsonlite::read_json(checked(manifest$owner_menu_preparation_approval),simplifyVector=FALSE)
need(identical(approval$answer,"Prepare width-based prior menu (Recommended)") &&
  identical(approval$numeric_priors_selected,FALSE) &&
  identical(approval$full_history_fitting_authorized,FALSE),"Menu preparation approval differs")
out <- file.path(runtime,"results");need(!file.exists(out),"Preserve existing results")
for(p in c("R/calibration/adopted_study_inputs.R","R/calibration/prior_review.R",
  "R/model_audit/quantile_math_v3.R","R/calibration/residual_width_menu.R"))source(file.path(repo,p))
owner <- adopted_study_inputs(checked(manifest$input_pointer),repo)
need(length(owner$origins)==47L && length(owner$catalogue)==51L,"Changed adopted input counts")
v <- owner$view("2021-01-23")
need(identical(v$view$effective_history_start,"1993-01-01"),"Full training history required")
need(!tail(v$view$observations$observed[,"gauge"],1L),"Gauge at issue day must remain unobserved")
direct <- list(enabled=TRUE,feature_names=colnames(v$view$features$X_history),
  prior_variance=1,discount=1-1e-10)
maps <- list()
for(variant in names(v$view$routes)) {
  m <- owner$map(v,variant,direct)
  need(identical(m$binding,m$calibration$binding) &&
    identical(m$binding,m$legacy_frame$shared_input_binding) &&
    identical(m$y,unname(v$view$observations$log1p_cms[,"gauge"])) &&
    identical(m$X,v$view$features$X_history) &&
    identical(m$observed_mask,v$view$observations$observed[,c("gauge","nwm","glofas")]) &&
    identical(m$binding$production_fitting_authorized,FALSE),"Adopted map changed arrays, masks or permissions")
  maps[[variant]] <- m$binding[c("variant","origin","history_rows","feature_identity_sha256",
    "product_identity_sha256","observation_identity_sha256")]
}
excluded <- vapply(Filter(function(x)!x$primary_input_eligible,owner$catalogue),`[[`,"","origin")
for(d in excluded)need(inherits(tryCatch(owner$view(d),error=identity),"error"),"Excluded origin read")
changed <- v;changed$adopted_study_input_context$release$sha256 <- strrep("0",64)
need(inherits(tryCatch(owner$map(changed,"N-M-T1",direct),error=identity),"error"),"Changed release mapped")

menu <- rwm_build()
need(nrow(menu$parameters)==48L && nrow(menu$skewness_sensitivity)==21L &&
  all(abs(menu$parameters$reference_width_p50-menu$parameters$width)<1e-12),"Width translation failed")
dir.create(out)
utils::write.csv(menu$parameters,file.path(out,"prior_parameters.csv"),row.names=FALSE,na="")
utils::write.csv(menu$skewness_sensitivity,file.path(out,"exal_skewness_sensitivity.csv"),row.names=FALSE)
report <- list(kind="adopted_input_and_width_menu_report_v1",status="PREPARATION_COMPLETE",
  source_release=owner$release$bindings,accepted_origins=length(owner$origins),
  retained_catalogue_origins=length(owner$catalogue),actual_readback_origins=1L,
  actual_model_mappings=length(maps),mappings=maps,excluded_origins_refused=excluded,
  changed_release_refused=TRUE,history_start="1993-01-01",origin="2021-01-23",
  history_rows=nrow(v$view$observations$raw_cms),gauge_at_T_observed=tail(v$view$observations$observed[,"gauge"],1L),
  fixture_direct_settings=direct,fixture_settings_selected=FALSE,
  menu=list(width_definition="conditional likelihood IQR at prior median variance/scale; exAL gamma=0 reference",
    widths=c(.25,.5,1),widths_are_proposals=TRUE,parameter_rows=nrow(menu$parameters),
    skewness_sensitivity_rows=nrow(menu$skewness_sensitivity),
    exal_gamma_prior_proposal=list(location=0,scale=1,df=5,truncated_to="native p0-specific support"),
    exal_gamma_sigma_prior_independence_preserved=TRUE,
    initial_state_priors_changed=FALSE,prior_menu_is_predictive_calibration=FALSE),
  model_fits_started=0L,numerical_diagnostics_repeated=0L,network_requests=0L,
  future_gauge_outcomes_used=FALSE,numeric_priors_selected=FALSE,calibration_agreed=FALSE,
  fitting_authorized=FALSE,article_changed=FALSE,raw_draws_saved=FALSE)
jsonlite::write_json(report,file.path(out,"report.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
cat("PASS: 47 accepted origins; one 1993-history readback,",length(maps),"maps; 48 unselected prior rows; 21 skewness checks; zero fits\n")
