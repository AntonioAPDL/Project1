# Read-only numerical review and forecast-only export. No fitting or selection.
# JSON decimals can round the entropy diagnostic by a few floating-point units.
# Every other field remains exact (allowing JSON integer/double representation).
qd_covariance_receipt_equal <- function(actual, recorded) {
  if(!is.list(actual) || !is.list(recorded) ||
    !identical(names(actual),names(recorded)) || !"prior_plus_entropy" %in% names(actual))return(FALSE)
  exact <- setdiff(names(actual),"prior_plus_entropy")
  if(!all(vapply(exact,function(k)isTRUE(all.equal(actual[[k]],recorded[[k]],
    tolerance=0,check.attributes=FALSE)),FALSE)))return(FALSE)
  a<-actual$prior_plus_entropy;b<-recorded$prior_plus_entropy
  if(!is.numeric(a) || !is.numeric(b) || length(a)!=1L || length(b)!=1L ||
    !is.finite(a) || !is.finite(b))return(FALSE)
  abs(a-b)<=64*.Machine$double.eps*max(abs(a),abs(b),.Machine$double.xmin)
}
qd_review_result <- function(result, receipt, campaign) {
  qd_need(identical(result$kind, "real_diagnostic_forecast_worker_v1") &&
    identical(result$variant, receipt$variant) &&
    identical(result$probability, receipt$probability) &&
    identical(result$converged, receipt$converged) &&
    identical(result$numerical_status, receipt$numerical_status),
    "Diagnostic result and receipt differ")
  for (key in c("source_adopted", "calibration_agreed", "production_fitting_qualified",
    "historical_draws_saved", "exact_restart"))
    qd_need(identical(result[[key]], FALSE), paste("Invalid diagnostic result scope:", key))
  qd_need(identical(result$target_dates, as.character(as.Date(campaign$origin)+1:28)),
    "Diagnostic forecast calendar changed")
  matrix <- if (startsWith(result$variant, "N-")) result$forecast_matrix else result$forecast_log1p
  qd_need(is.matrix(matrix) && is.numeric(matrix) &&
    identical(dim(matrix), c(as.integer(campaign$n_draws), 28L)) && all(is.finite(matrix)),
    "Diagnostic predictive matrix is incomplete or nonfinite")
  covariance <- result$endpoint_summaries$covariance
  qd_need(is.matrix(covariance) && nrow(covariance)==ncol(covariance) &&
    length(result$endpoint_summaries$mean)==nrow(covariance) &&
    all(is.finite(covariance)) && all(is.finite(result$endpoint_summaries$mean)),
    "Invalid endpoint moments")
  relative_asymmetry <- max(abs(covariance-t(covariance)))/max(1,max(abs(covariance)))
  eigenvalues <- eigen((covariance+t(covariance))/2, symmetric=TRUE, only.values=TRUE)$values
  covariance_ok <- relative_asymmetry<=1e-8 && min(eigenvalues)>= -1e-8*max(1,max(abs(eigenvalues)))
  qd_need(covariance_ok, "Endpoint covariance is materially asymmetric or indefinite")
  non_gaussian <- !startsWith(result$variant, "N-")
  raw_finite <- if (non_gaussian) all(is.finite(expm1(pmax(matrix,0)))) else all(matrix>=0)
  if (non_gaussian) {
    qd_need(identical(result$binding$synthetic_fixture,FALSE) &&
      identical(result$binding$historical_availability_qualified,FALSE) &&
      identical(result$binding$production_fitting_authorized,FALSE),
      "Diagnostic input binding was promoted")
    qd_need(length(result$factor_counts)>0L && all(is.finite(result$factor_counts)) &&
      all(result$factor_counts>0L), "Missing actual likelihood counts")
  }
  witness_ok<-NULL
  if(non_gaussian && qd_observed_campaign(campaign)) {
    mon<-result$iteration_observability
    qd_need(isTRUE(mon$stopping_rule_changed) && identical(mon$policy,campaign$iteration_policy),
      "Iteration monitoring policy differs")
    qd_checked(mon$metrics);witness<-qd_read(qd_checked(mon$witness))
    witness_ok<-isTRUE(witness$original_unchanged) && !isTRUE(witness$accepted_fit_replaced) &&
      isTRUE(witness$theta_update) && !isTRUE(witness$frozen) && isTRUE(witness$scaled_map_screen)
    qd_need(witness$original_iteration==result$iterations &&
      witness$witness_iteration==result$iterations+1L,"Witness is not one additional sweep")
  }
  if(qd_covariance_campaign(campaign))qd_need(
    qd_covariance_receipt_equal(result$covariance_coordinate,receipt$covariance_coordinate) &&
    identical(result$covariance_coordinate$method,"iw_coordinate") &&
    isTRUE(result$covariance_coordinate$recomputation_passed) &&
    result$covariance_coordinate$updated_concentration==366 &&
    identical(result$covariance_coordinate$global_fixed_model_ELBO_certified,FALSE),
    "Missing or inconsistent conditional IW coordinate evidence")
  list(covariance_coordinate=result$covariance_coordinate,forecast_finite=TRUE, inverse_transform_finite=raw_finite,
    covariance_relative_asymmetry=relative_asymmetry,
    covariance_minimum_eigenvalue=min(eigenvalues), covariance_check_passed=covariance_ok,
    observed_stopping_criteria_satisfied=isTRUE(result$converged),
    factor_quadrature_accepted=if(non_gaussian)isTRUE(result$factor_quadrature_accepted)else NA,
    warning_count=length(result$warnings),
    copied_sweep_check_passed=witness_ok,
    final_state_factor_consistency=if(non_gaussian)NULL else result$consistency,
    posterior_accuracy_assessed=FALSE, production_fitting_qualified=FALSE)
}

qd_build_report <- function(repo, runtime, output_dir) {
  qd_need(!file.exists(output_dir), "Use a new diagnostic report directory")
  campaign <- qd_read(file.path(runtime,"campaign.json")); qd_validate_campaign(campaign)
  snapshot <- qd_read(qd_checked(campaign$snapshot))
  invisible(lapply(snapshot$files,qd_checked))
  state <- qd_read(file.path(runtime,"state.json"))
  qd_need(length(state$completed)>0L, "No returned diagnostics to review")
  own_source <- qd_ref(file.path(repo,"R/calibration/real_diagnostic_report.R"))
  results <- receipts <- reviews <- list()
  for (id in names(state$completed)) {
    receipt <- qd_read(qd_checked(state$completed[[id]]$receipt))
    result <- readRDS(qd_checked(receipt$forecast))
    common_ref<-qd_ref(file.path(runtime,"input.rds"))
    reused<-startsWith(id,"N-") && identical(campaign$kind,"approved_quantile_iteration_diagnostic_v2") &&
      identical(state$completed[[id]]$receipt,campaign$reused_gaussian[[id]]) &&
      identical(result$input_refs[[1L]]$sha256,common_ref$sha256)
    qd_need(identical(result$input_refs[[1L]],common_ref) || reused,
      "Diagnostic did not use the common prepared input")
    invisible(lapply(result$input_refs,qd_checked))
    reviews[[id]] <- qd_review_result(result,receipt,campaign)
    results[[id]] <- result; receipts[[id]] <- receipt
  }
  qd_need(dir.create(output_dir,recursive=TRUE), "Cannot create diagnostic report directory")
  table <- do.call(rbind,lapply(names(results),function(id) {
    r <- results[[id]]; v <- reviews[[id]]
    data.frame(id=id,variant=r$variant,probability=if(is.null(r$probability))NA_real_ else r$probability,
      numerical_status=r$numerical_status,criteria_satisfied=isTRUE(r$converged),
      iterations=if(is.null(r$iterations))NA_integer_ else r$iterations,
      elapsed_seconds=r$elapsed_seconds,factor_quadrature_accepted=v$factor_quadrature_accepted,
      inverse_transform_finite=v$inverse_transform_finite,
      covariance_minimum_eigenvalue=v$covariance_minimum_eigenvalue,
      warnings=length(r$warnings), stringsAsFactors=FALSE)
  }))
  utils::write.csv(table,file.path(output_dir,"constituents.csv"),row.names=FALSE)
  source_refs <- list(campaign$snapshot,own_source,qd_ref(file.path(runtime,"campaign.json")))
  completed_variants <- character()
  for (variant in calibration_models()) {
    group <- Filter(function(r)identical(r$variant,variant),results)
    gaussian <- startsWith(variant,"N-")
    if (!length(group) || (!gaussian && (length(group)!=7L ||
        !identical(sort(unname(vapply(group,`[[`,0,"probability"))),cco_probabilities)))) next
    ids <- names(group)
    # Overflow is recorded as a diagnostic failure, never made finite by
    # truncating a fitted predictive tail.
    if (!all(vapply(reviews[ids],function(v)isTRUE(v$inverse_transform_finite),FALSE))) next
    statuses <- unique(vapply(group,`[[`,"","numerical_status"))
    iterations <- vapply(group,function(r)if(is.null(r$iterations))0 else as.numeric(r$iterations),0)
    refs <- lapply(receipts[ids],function(r)r$forecast)
    common <- list(run_id=paste0("real_diagnostic_",variant),origin=campaign$origin,
      role="calibration",variant=variant,decision_time=paste0(campaign$origin,"T23:59:00Z"),
      source_revision=snapshot$original_revision,effective_config=list(
        purpose="approved_real_numerical_diagnostic_only",source_adopted=FALSE,
        calibration_agreed=FALSE,full_history_fitting=FALSE,
        actual_controls=lapply(group,function(r)list(probability=r$probability,controls=r$actual_controls))),
      seed=list(fit=if(gaussian)20261215L else 20261206L,
        forecast=if(gaussian)20261316L else 4811L),
      status=if(length(statuses)==1L)statuses[[1L]]else"constituent_statuses_differ",
      iterations=max(iterations),diagnostics_qualified=FALSE,
      representation_kind="monte_carlo_marginals",source_refs=source_refs,input_refs=refs)
    destination <- file.path(output_dir,"compact",variant)
    endpoints <- lapply(group,`[[`,"endpoint_summaries")
    if (gaussian) {
      calibration_finalize_forecast(group[[1L]]$adapted,group[[1L]]$target_dates,common,
        destination,endpoint_summaries=endpoints,
        adapter_source=file.path(repo,"R/calibration/driver_adapters.R"))
    } else {
      constituents <- lapply(seq_along(group),function(k) {
        r <- group[[k]]; meta <- common
        meta$run_id <- paste0(common$run_id,"_q",round(100*r$probability))
        meta$status <- r$numerical_status; meta$iterations <- iterations[k]
        meta$seed <- list(fit=20261206L,forecast=4811L,
          state_location=4811L+round(100*r$probability),
          predictive_residual=5831L+round(100*r$probability),
          scale_shape_stream="continues_after_state_location_without_reset")
        calibration_quantile_constituent(r$forecast_log1p,r$probability,r$target_dates,meta,
          common$run_id,"log1p_cms",projection=list(
            method=if(grepl("-U-T1$",variant))
              "joint_endpoint_recursive_discount_full_loading_then_exal_replicates"else
              "native_forecast_gaussian_marginals_full_loading_then_exal_replicates",
            rng=meta$seed,source_refs=source_refs), model_specification=r$model_specification)
      })
      calibration_finalize_quantile_constituents(TRUE,constituents,common,destination,4811L,
        n_samp=as.integer(campaign$n_draws),grid_M=1001L,repo_root=repo,
        endpoint_summaries=endpoints)
    }
    replay <- cco_read(destination,expected_role="calibration")$record
    qd_need(is.null(replay$scores) && is.null(replay$verification) &&
      !replay$metadata$diagnostics_qualified, "Diagnostic export acquired a score or qualified status")
    completed_variants <- c(completed_variants,variant)
  }
  # Draws from a single fitted quantile model are explicitly distinguished from
  # the seven-quantile synthesis. No future observations are read for this plot.
  x <- readRDS(file.path(runtime,"input.rds"))
  dates <- as.Date(x$view$calendar$state_dates)
  history <- x$view$observations$log1p_cms[,1L]
  keep <- tail(seq_along(dates),30L)
  pdf_path <- file.path(output_dir,"diagnostic_forecasts_log1p.pdf")
  grDevices::pdf(pdf_path,width=10,height=7)
  on.exit(grDevices::dev.off(),add=TRUE)
  for (id in names(results)) {
    r <- results[[id]]
    matrix <- if(startsWith(r$variant,"N-"))log1p(r$forecast_matrix)else pmax(r$forecast_log1p,0)
    q <- apply(matrix,2L,stats::quantile,probs=c(.05,.5,.95),names=FALSE)
    targets <- as.Date(r$target_dates)
    graphics::plot(c(dates[keep],targets),c(history[keep],rep(NA_real_,28)),type="l",
      xlab="UTC day",ylab="log(1 + discharge [m3/s])",ylim=range(history[keep],q,na.rm=TRUE),
      main=paste(id,"- numerical diagnostic"),sub=paste(r$numerical_status,
        if(startsWith(r$variant,"N-"))"Gaussian predictive distribution"else"Single quantile-model predictive distribution"))
    graphics::polygon(c(targets,rev(targets)),c(q[1,],rev(q[3,])),
      col=grDevices::adjustcolor("steelblue",.25),border=NA)
    graphics::lines(targets,q[2,],col="steelblue",lwd=2)
    graphics::abline(v=as.Date(campaign$origin),lty=2)
    graphics::legend("topleft",c("Historical gauge","Predictive median","90% predictive interval"),
      col=c("black","steelblue","steelblue"),lty=c(1,1,1),bty="n")
  }
  grDevices::dev.off(); on.exit(NULL,add=FALSE)
  files <- list.files(output_dir,recursive=TRUE,full.names=TRUE)
  report <- list(kind="bounded_real_diagnostic_review_v1",origin=campaign$origin,
    history_start=campaign$history_start,returned_constituents=nrow(table),total_constituents=if(qd_extension_campaign(campaign) || qd_covariance_campaign(campaign))2L else 45L,
    remaining_constituents=(if(qd_extension_campaign(campaign) || qd_covariance_campaign(campaign))2L else 45L)-nrow(table),criteria_satisfied=sum(table$criteria_satisfied),
    complete_forecast_variants=completed_variants,reviews=reviews,
    constituent_receipts=lapply(names(state$completed),function(id)state$completed[[id]]$receipt),
    source_refs=source_refs,files=lapply(files,qd_ref),source_adopted=FALSE,
    calibration_agreed=FALSE,production_fitting_qualified=FALSE,posterior_accuracy_assessed=FALSE,
    forecast_skill_evaluated=FALSE,verification_outcomes_read=FALSE)
  jsonlite::write_json(report,file.path(output_dir,"report.json"),auto_unbox=TRUE,
    pretty=TRUE,digits=NA,null="null",na="null")
  invisible(report)
}
