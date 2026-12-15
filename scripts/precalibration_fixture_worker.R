#!/usr/bin/env Rscript
# Restricted synthetic worker and all-model compact finalizer.
args <- commandArgs(TRUE)
stopifnot(length(args) >= 3L)
mode <- args[1L]; repo <- normalizePath(args[2L], mustWork = TRUE)
runtime <- normalizePath(args[3L], mustWork = TRUE); setwd(repo)
source(file.path(repo, "R/calibration/precalibration_producer.R")); pc_load(repo)
manifest <- jsonlite::read_json(file.path(runtime, "campaign.json"), simplifyVector = FALSE)
stopifnot(identical(manifest$kind, "synthetic_precalibration_qualification_v1"),
  identical(manifest$calibration_agreed, FALSE), identical(manifest$real_data_fits_authorized, FALSE))
if (mode == "prepare") {
  for (variant in calibration_models()) pc_make_fixture(repo,
    file.path(runtime, "fixtures", variant), variant)
} else if (mode == "fit") {
  stopifnot(length(args) == 6L)
  id <- args[4L]; variant <- args[5L]; p <- if (args[6L] == "none") NULL else as.numeric(args[6L])
  stopifnot(grepl("^[A-Za-z0-9_.-]+$", id))
  out <- file.path(runtime, "jobs", id)
  stopifnot(!file.exists(out)); dir.create(out, recursive = TRUE)
  result <- pc_make_result(repo, file.path(runtime, "fixtures", variant), out, variant, p,
    driver_out = file.path(runtime, "drivers", id))
  result$input_refs <- list(pc_ref(file.path(runtime, "fixtures", variant, "fixture.rds")))
  if (!startsWith(variant, "N-")) result$input_refs <- c(result$input_refs,
    list(pc_ref(file.path(runtime, "fixtures", variant, "shared_quantile_input.rds")),
      pc_ref(file.path(runtime, "fixtures", variant, "fixture_manifest.json"))))
  result$source_refs <- list(pc_ref(file.path(runtime, "source_snapshot.json")))
  cco_check_small(result$controls, "effective numerical controls")
  saveRDS(result, file.path(out, "forecast_worker.rds"), compress = "gzip")
  jsonlite::write_json(list(kind = result$kind, status = "PASS_SYNTHETIC_WORKER",
    variant = variant, probability = p, iterations = result$diagnostics$iterations,
    diagnostics = result$diagnostics, elapsed_seconds = result$elapsed_seconds,
    source_adopted = FALSE, production_fitting_qualified = FALSE,
    historical_draws_saved = FALSE, forecast = pc_ref(file.path(out, "forecast_worker.rds"))),
    file.path(out, "receipt.json"), pretty = TRUE, auto_unbox = TRUE, digits = NA, null = "null")
} else if (mode == "parity") {
  stopifnot(length(args) == 6L)
  id <- args[4L]; variant <- args[5L]; p <- as.numeric(args[6L])
  completed <- jsonlite::read_json(file.path(runtime, "state.json"), simplifyVector = FALSE)$completed[[id]]
  current_receipt <- jsonlite::read_json(completed$receipt$path, simplifyVector = FALSE)
  current <- readRDS(current_receipt$forecast$path)
  # The unchanged disk capture is an independent execution of the old adapter.
  ref <- pc_quantile_fit(repo, file.path(runtime, "fixtures", variant),
    file.path(runtime, "reference_drivers", id), variant, p, "disk_reference")
  pred <- pc_quantile_predict(ref)
  theta <- ref$capture$new.theta.out
  stopifnot(identical(current$forecast_log1p, pred$forecast_log1p),
    identical(current$endpoint_summaries$mean, as.numeric(theta$sm[, ncol(theta$sm)])),
    identical(current$endpoint_summaries$covariance, theta$sC[, , dim(theta$sC)[3L]]),
    identical(current$controls, pc_controls(ref$capture$local_scope)))
  jsonlite::write_json(list(status = "PASS_EXACT_PREDICTION_ENDPOINT_CONTROL_PARITY",
    variant = variant, probability = p, maximum_prediction_error = 0,
    reference_fit = TRUE, tolerance = 0, real_data_fit = FALSE,
    forecast_ref = pc_ref(current_receipt$forecast$path)),
    file.path(runtime, paste0("parity_", id, ".json")), pretty = TRUE, auto_unbox = TRUE)
} else if (mode == "assemble") {
  tag <- if (length(args) == 4L) args[4L] else ""
  stopifnot(!nzchar(tag) || grepl("^r[0-9]+$", tag))
  suffix <- if (nzchar(tag)) paste0("_", tag) else ""
  out <- file.path(runtime, paste0("compact", suffix))
  stopifnot(!file.exists(out)); dir.create(out)
  jobs <- jsonlite::read_json(file.path(runtime, "campaign.json"), simplifyVector = FALSE)$jobs
  completed <- jsonlite::read_json(file.path(runtime, "state.json"), simplifyVector = FALSE)$completed
  job_path <- function(j) jsonlite::read_json(completed[[j$id]]$receipt$path, simplifyVector = FALSE)$forecast$path
  all_results <- lapply(jobs, function(j) readRDS(job_path(j)))
  names(all_results) <- vapply(jobs, function(j) j$id, "")
  rows <- list(); plots <- file.path(runtime, paste0("synthetic_forecasts_log1p", suffix, ".pdf"))
  own_path <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  stopifnot(length(own_path) == 1L, file.exists(own_path))
  grDevices::pdf(plots, width = 10, height = 7)
  for (variant in calibration_models()) {
    group <- Filter(function(x) identical(x$variant, variant), all_results)
    f <- readRDS(file.path(runtime, "fixtures", variant, "fixture.rds"))
    targets <- f$fixture$view$calendar$forecast_dates
    refs <- lapply(jobs[vapply(jobs, function(j) identical(j$variant, variant), FALSE)],
      function(j) pc_ref(job_path(j)))
    controls <- lapply(group, function(x) list(probability = x$probability, controls = x$controls))
    common <- list(run_id = paste0("bounded_", variant), origin = f$fixture$view$origin,
      role = "fixture", variant = variant, decision_time = paste0(f$fixture$view$origin, "T23:59:00Z"),
      source_revision = manifest$baseline_revision, effective_config = list(
        purpose = "synthetic_qualification_only", actual_controls = controls,
        input_binding = f$binding, quantile_factor_method = "structured_ig_synthetic_only"),
      seed = list(fit = if (startsWith(variant, "N-")) 20261208L else 20261206L,
        forecast = if (startsWith(variant, "N-")) 20261309L else 4811L),
      status = group[[1L]]$diagnostics$status,
      iterations = max(vapply(group, function(x) x$diagnostics$iterations, 0)),
      diagnostics_qualified = FALSE, representation_kind = "monte_carlo_marginals",
      source_refs = list(pc_ref(file.path(runtime, "source_snapshot.json")), pc_ref(own_path)), input_refs = refs)
    truth_path <- file.path(runtime, "fixtures", variant, "fixture.rds")
    endpoints <- lapply(group, function(x) x$endpoint_summaries)
    if (startsWith(variant, "N-")) {
      stopifnot(length(group) == 1L)
      result <- calibration_finalize_forecast(group[[1L]]$adapted, targets, common,
        file.path(out, variant), observed_raw = f$fixture$truth_raw,
        verification_refs = list(pc_ref(truth_path)), endpoint_summaries = endpoints,
        adapter_source = file.path(repo, "R/calibration/driver_adapters.R"))
    } else {
      stopifnot(length(group) == 7L)
      constituents <- lapply(seq_along(group), function(k) {
        item <- group[[k]]; meta <- common
        meta$run_id <- paste0(common$run_id, "_", k); meta$seed <- item$seed
        calibration_quantile_constituent(item$forecast_log1p, item$probability,
          targets, meta, common$run_id, "log1p_cms",
          projection = list(method = item$projection$method, rng = item$seed,
            source_refs = item$source_refs), model_specification = item$model_specification)
      })
      result <- calibration_finalize_quantile_constituents(TRUE, constituents, common,
        file.path(out, variant), 4811L, n_samp = 64L, grid_M = 101L,
        support_policy = "clip_zero", repo_root = repo, observed_raw = f$fixture$truth_raw,
        verification_refs = list(pc_ref(truth_path)), endpoint_summaries = endpoints)
    }
    record <- cco_read(file.path(out, variant))$record
    # Independent score formulas: pairwise finite-ensemble CRPS and interval WIS.
    x <- record$forecast_matrix; y <- f$fixture$truth_raw
    crps <- vapply(1:28, function(h) mean(abs(x[, h] - y[h])) -
      .5*mean(abs(outer(x[, h], x[, h], "-"))), 0)
    q <- record$final_quantiles_raw
    interval_wis <- vapply(1:28, function(h) {
      sum_scores <- .5*abs(y[h] - q[4L, h])
      for (k in 1:3) {
        alpha <- 2*cco_probabilities[k]; lo <- q[k, h]; hi <- q[8L-k, h]
        sum_scores <- sum_scores + alpha/2*(hi-lo + 2/alpha*
          (max(lo-y[h], 0)+max(y[h]-hi, 0)))
      }
      sum_scores/3.5
    }, 0)
    score_error <- max(abs(crps-record$scores$per_target$crps_ecdf_raw),
      abs(interval_wis-record$scores$per_target$wis_raw))
    scaled_score_error <- max(abs(crps-record$scores$per_target$crps_ecdf_raw)/pmax(1,abs(crps)),
      abs(interval_wis-record$scores$per_target$wis_raw)/pmax(1,abs(interval_wis)))
    stopifnot(scaled_score_error < 1e-12)
    yy <- log1p(x); qq <- apply(yy, 2, stats::quantile, probs = c(.05,.5,.95), names = FALSE)
    graphics::plot(1:28, log1p(y), type = "l", lwd = 2, col = "black",
      xlab = "Forecast lead (days)", ylab = "log(1 + discharge [m3/s])",
      main = paste(variant, "- synthetic implementation check"),
      ylim = range(qq, log1p(y)))
    graphics::polygon(c(1:28, 28:1), c(qq[1,], rev(qq[3,])),
      col = grDevices::adjustcolor("steelblue", .2), border = NA)
    graphics::lines(1:28, qq[2,], col = "steelblue", lwd = 2)
    graphics::lines(1:28, log1p(y), lwd = 2)
    graphics::abline(v = 8.5, lty = 3)
    graphics::legend("topleft", c("Synthetic observation", "Predictive median", "90% predictive interval"),
      col = c("black", "steelblue", grDevices::adjustcolor("steelblue", .4)),
      lty = c(1,1,1), bty = "n")
    rows[[variant]] <- list(status = "PASS_SYNTHETIC_FIT_TO_COMPACT", constituents = length(group),
      independent_score_max_error = score_error,
      independent_score_max_scaled_error = scaled_score_error,
      retained_compact_bytes = sum(file.info(list.files(file.path(out, variant), full.names = TRUE))$size),
      files = lapply(list.files(file.path(out, variant), full.names = TRUE), pc_ref))
  }
  grDevices::dev.off()
  jsonlite::write_json(list(status = "PASS_SYNTHETIC_ALL_NINE", variants = rows,
    forecast_pdf = pc_ref(plots), source_adopted = FALSE, calibration_agreed = FALSE,
    production_fitting_qualified = FALSE, posterior_accuracy_assessed = FALSE),
    file.path(runtime, if (nzchar(tag)) paste0("assembly.", tag, ".json") else "assembly.json"),
    pretty = TRUE, auto_unbox = TRUE, digits = NA)
} else if (mode == "readback") {
  tag <- if (length(args) == 4L) args[4L] else ""
  stopifnot(!nzchar(tag) || grepl("^r[0-9]+$", tag))
  suffix <- if (nzchar(tag)) paste0("_", tag) else ""
  for (variant in calibration_models()) {
    result <- cco_read(file.path(runtime, paste0("compact", suffix), variant), expected_role = "fixture")
    stopifnot(result$record$metadata$diagnostics_qualified == FALSE)
  }
} else stop("Unknown mode")
