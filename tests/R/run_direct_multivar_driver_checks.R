#!/usr/bin/env Rscript
# Four actual median AL/exAL M-T0/M-T1 routes on a deterministic bounded fixture.
# Uses the established offline AST adapter, retains its native mathematics, and
# captures four sweeps without calling them converged. No real fitting inputs.
args <- commandArgs(TRUE)
if (length(args) != 1L) stop("Supply a new evidence directory outside the repository")
root <- normalizePath(getwd()); out <- normalizePath(args[1L], mustWork = FALSE)
verify_only <- identical(Sys.getenv("DIRECT_DRIVER_VERIFY_ONLY", "0"), "1")
if (startsWith(out, paste0(root, "/")) || (!verify_only && dir.exists(out)) || (verify_only && !dir.exists(out))) stop("Use a new outside evidence directory, or explicitly verify an existing one")
if (!verify_only) dir.create(out, recursive = TRUE)
shared_cache <- Sys.getenv("DIRECT_DRIVER_NATIVE_CACHE", "")
if (!verify_only && nzchar(shared_cache)) {
  if (!dir.exists(shared_cache) || !file.symlink(normalizePath(shared_cache), file.path(out, "native_cache"))) stop("Cannot reuse declared native cache")
}
source_paths <- c("DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r",
  "DISC_kalman_synth.cpp", "DISC_kalman_synth_transfer_forecast.cpp",
  "R/unified/covariate_state_spec.R", "R/unified/families/exdqlm_multivar_direct.R", "R/disc_w/05_save_state.R")
source_hashes <- setNames(vapply(source_paths, function(path) digest::digest(file = path, algo = "sha256"), ""), source_paths)
if (verify_only) {
  recorded <- unlist(jsonlite::read_json(file.path(out, "source_hashes.json")))
  if (!identical(recorded, source_hashes)) stop("Verification requires the exact recorded production sources")
} else jsonlite::write_json(as.list(source_hashes), file.path(out, "source_hashes.json"), auto_unbox = TRUE, pretty = TRUE)
fixture <- file.path(out, "fixture")
status <- if (verify_only) 0L else system2("python3", c(shQuote(file.path(root, "scripts/prepare_quantile_audit_fixtures.py")), shQuote(fixture), "12", "8", "24"))
if (status != 0L) stop("Synthetic fixture preparation failed")
settings <- c(DIRECT_REGRESSION_ENABLED = "true", DIRECT_REGRESSION_FEATURES = "PPT,SOIL",
  DIRECT_REGRESSION_PRIOR_VARIANCE = "0.5", DIRECT_REGRESSION_DISCOUNT = "0.9999",
  UNIFIED_TRANSFER_FEATURE_MODE = "custom", UNIFIED_TRANSFER_FEATURE_COLUMNS = "PPT,SOIL",
  CALIBRATION_INPUT_SPEC = "", MODEL_AUDIT_CAPTURE_MODE = "full",
  OMP_NUM_THREADS = "1", OPENBLAS_NUM_THREADS = "1", MKL_NUM_THREADS = "1")
do.call(Sys.setenv, as.list(settings))
if (!verify_only) jsonlite::write_json(list(kind = "bounded_synthetic_direct_multivar_checks", history_rows = 24L,
  horizons = c(12L, 8L), sweeps = 4L, p0 = .5, direct_controls = as.list(settings),
  statement = "Fixture controls qualify implementation; they select no production parameters and establish no convergence or predictive advantage"),
  file.path(out, "test_contract.json"), auto_unbox = TRUE, pretty = TRUE)
for (route in c("drop", "keep")) for (family in c("al", "exal")) {
  destination <- file.path(out, paste(route, family, sep = "_"))
  log <- paste0(destination, ".log")
  rc <- if (verify_only) 0L else system2(file.path(R.home("bin"), "Rscript"), c(shQuote(file.path(root, "scripts/run_quantile_audit_integration.R")),
    route, family, "sample", shQuote(fixture), shQuote(destination), ".5", "short", "structured_ig"), stdout = log, stderr = log)
  if (rc != 0L) stop("Actual route failed: ", route, "/", family, "; inspect ", log)
  evidence <- jsonlite::read_json(file.path(destination, "evidence.json"))
  if (any(vapply(evidence$rows, function(x) x$status != "pass", logical(1)))) stop("Actual driver evidence did not pass: ", destination)
  loop <- readRDS(file.path(destination, "loop_exit.rds")); cap <- readRDS(file.path(destination, "after_sampling.rds"))
  meta <- cap$new.theta.out$direct_regression_metadata
  stopifnot(!is.null(meta), cap$iter == 4L, identical(meta$specification_id, "direct_transfer_v1"),
    cap$p == 7L, nrow(cap$new.theta.out$sm) == 26L, dim(cap$FF)[1L] == 26L,
    nrow(cap$new.theta.out$sm_ens[[1L]]) == if (route == "keep") 26L else 23L,
    nrow(cap$new.theta.out$sm_ens[[2L]]) == if (route == "keep") 19L else 16L,
    identical(meta$transfer_forecast_active, route == "keep"),
    identical(dim(meta$gauge_loadings_forecast[[1L]]), c(8L, if (route == "keep") 26L else 23L)),
    identical(dim(meta$gauge_loadings_forecast[[2L]]), c(4L, if (route == "keep") 19L else 16L)))
  local <- loop$local_scope
  for (tt in 1:24) {
    H <- matrix(loop$FF[, , tt], nrow = nrow(loop$new.theta.out$sm))
    mean <- as.numeric(crossprod(H, loop$new.theta.out$sm[, tt]))
    second <- mean^2 + diag(crossprod(H, loop$new.theta.out$sC[, , tt] %*% H))
    stopifnot(max(abs(mean - loop$new.theta.out$exps[, tt])) < 1e-9,
      max(abs(second - loop$new.theta.out$exps2[, tt])) < 1e-9,
      all(H[1:2, ] == local$.direct_design$history[tt, ]))
  }
  for (s in 1:2) for (lead in seq_len(ncol(loop$new.theta.out$sm_ens[[s]]))) {
    H <- local$FF_list[[s]][, , lead, drop = FALSE]
    H <- matrix(H, nrow = dim(H)[1L])
    mean <- as.numeric(crossprod(H, loop$new.theta.out$sm_ens[[s]][, lead]))
    second <- mean^2 + diag(crossprod(H, loop$new.theta.out$sC_ens[[s]][, , lead] %*% H))
    date <- if (s == 1L) lead else 8L + lead
    stopifnot(max(abs(mean - loop$new.theta.out$exps[2:(ncol(H) + 1L), 24L + date])) < 1e-9,
      max(abs(second - loop$new.theta.out$exps2[2:(ncol(H) + 1L), 24L + date])) < 1e-9)
  }
  saved <- list.files(destination, pattern = "_direct_v1\\.RData$", full.names = TRUE)
  stopifnot(length(saved) == 1L)
  reloaded <- new.env(parent = emptyenv()); loaded_names <- load(saved, reloaded)
  metadata_name <- grep("^direct_regression_metadata_", loaded_names, value = TRUE)
  stopifnot(length(metadata_name) == 1L, identical(get(metadata_name, reloaded), meta))
  if (family == "al") stopifnot(all(cap$new.gamsig.out$E.gam == 0))
  cat(sprintf("PASS actual %s/%s median four-sweep sampling/save/readback with direct regression, day8/day9 and full moments\n", route, family))
}

final_hashes <- setNames(vapply(source_paths, function(path) digest::digest(file = path, algo = "sha256"), ""), source_paths)
if (!identical(final_hashes, source_hashes)) stop("Sources changed during the checks; repeat from the final sources")
cat("All four actual multivariate direct-regression driver checks passed with unchanged source identities.\n")
