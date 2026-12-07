#!/usr/bin/env Rscript
# Two prespecified tail fixtures: lower exAL M-T1 and upper AL M-T0.
# Reuse an already verified deterministic 24-row, 12/8-day fixture and cache.
args <- commandArgs(TRUE)
if (length(args) != 1L) stop("Supply the existing multivariate median evidence directory")
root <- normalizePath(getwd()); out <- normalizePath(args[1L]); fixture <- file.path(out, "fixture")
manifest <- jsonlite::read_json(file.path(fixture, "fixture_manifest.json"))
stopifnot(identical(manifest$kind, "deterministic_synthetic"), manifest$history_rows == 24L,
  identical(as.integer(unlist(manifest$forecast_horizons)), c(12L, 8L)))
settings <- c(DIRECT_REGRESSION_ENABLED = "true", DIRECT_REGRESSION_FEATURES = "PPT,SOIL",
  DIRECT_REGRESSION_PRIOR_VARIANCE = "0.5", DIRECT_REGRESSION_DISCOUNT = "0.9999",
  UNIFIED_TRANSFER_FEATURE_MODE = "custom", UNIFIED_TRANSFER_FEATURE_COLUMNS = "PPT,SOIL",
  CALIBRATION_INPUT_SPEC = "", MODEL_AUDIT_CAPTURE_MODE = "full",
  OMP_NUM_THREADS = "1", OPENBLAS_NUM_THREADS = "1", MKL_NUM_THREADS = "1")
do.call(Sys.setenv, as.list(settings))
cases <- list(list(route = "keep", family = "exal", probability = .05),
              list(route = "drop", family = "al", probability = .95))
for (case in cases) {
  tag <- sprintf("%s_%s_q%02d", case$route, case$family, round(100 * case$probability))
  destination <- file.path(out, tag)
  if (dir.exists(destination)) stop("Tail evidence directory already exists: ", destination)
  rc <- system2(file.path(R.home("bin"), "Rscript"), c(shQuote(file.path(root, "scripts/run_quantile_audit_integration.R")),
    case$route, case$family, "sample", shQuote(fixture), shQuote(destination), as.character(case$probability), "short", "structured_ig"),
    stdout = paste0(destination, ".log"), stderr = paste0(destination, ".log"))
  if (rc != 0L) stop("Tail driver failed: ", tag)
  evidence <- jsonlite::read_json(file.path(destination, "evidence.json"))
  stopifnot(all(vapply(evidence$rows, function(x) identical(x$status, "pass"), logical(1))))
  cap <- readRDS(file.path(destination, "after_sampling.rds")); loop <- readRDS(file.path(destination, "loop_exit.rds"))
  stopifnot(cap$iter == 4L, nrow(cap$new.theta.out$sm) == 26L,
    identical(cap$new.theta.out$direct_regression_metadata$specification_id, "direct_transfer_v1"),
    length(list.files(destination, pattern = "_direct_v1\\.RData$")) == 1L)
  for (s in 1:2) for (lead in seq_len(ncol(loop$new.theta.out$sm_ens[[s]]))) {
    H <- matrix(loop$local_scope$FF_list[[s]][, , lead], nrow = nrow(loop$new.theta.out$sm_ens[[s]]))
    mu <- as.numeric(crossprod(H, loop$new.theta.out$sm_ens[[s]][, lead]))
    second <- mu^2 + diag(crossprod(H, loop$new.theta.out$sC_ens[[s]][, , lead] %*% H))
    at <- 24L + if (s == 1L) lead else 8L + lead
    stopifnot(max(abs(mu - loop$new.theta.out$exps[2:(ncol(H) + 1L), at])) < 1e-9,
      max(abs(second - loop$new.theta.out$exps2[2:(ncol(H) + 1L), at])) < 1e-9)
  }
  if (case$family == "al") stopifnot(all(cap$new.gamsig.out$E.gam == 0))
  jsonlite::write_json(list(kind = "bounded_synthetic_tail_direct_check", route = case$route,
    family = case$family, probability = case$probability, sweeps = 4L, history_rows = 24L,
    horizons = c(12L, 8L), controls = as.list(settings), iteration_cap_is_not_convergence = TRUE,
    source_hashes = jsonlite::read_json(file.path(out, "source_hashes.json"))),
    file.path(destination, "direct_tail_contract.json"), pretty = TRUE, auto_unbox = TRUE)
  cat("PASS bounded tail ", tag, ": actual four-sweep sampling/save route and complete forecast moment identities\n", sep = "")
}
