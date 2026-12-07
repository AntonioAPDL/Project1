#!/usr/bin/env Rscript
# Correct the layout of saved final-segment draws through the actual new sampler,
# replaying the same already-generated MASS variates. No fitting or new RNG use.
args <- commandArgs(TRUE)
if (length(args) != 2L) stop("Supply the earlier bounded evidence directory and a new replay directory")
root <- normalizePath(getwd()); old <- normalizePath(args[1L]); out <- normalizePath(args[2L], mustWork = FALSE)
if (dir.exists(out) || startsWith(out, paste0(root, "/"))) stop("Replay directory must be new and outside the repository")
dir.create(out, recursive = TRUE)
old_hashes <- unlist(jsonlite::read_json(file.path(old, "source_hashes.json")))
current_hashes <- setNames(vapply(names(old_hashes), function(path) digest::digest(file = path, algo = "sha256"), ""), names(old_hashes))
legacy_assignment <- "    samples[,t,] <- mvrnorm(n = n.sample, mu = mu[,t], Sigma = S[,,t])"
new_assignment <- paste(c(
  "    draw_matrix <- mvrnorm(n = n.sample, mu = mu[,t], Sigma = S[,,t])",
  "    if (DISC_DIRECT_DIM > 0L) {",
  "      # MASS returns draw x state; the saved cube is state x time x draw.",
  "      samples[,t,] <- t(matrix(draw_matrix, nrow = n.sample, ncol = p))",
  "    } else {",
  "      samples[,t,] <- draw_matrix",
  "    }"), collapse = "\n")
for (path in names(old_hashes)) {
  if (path %in% c("DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")) {
    bytes <- readChar(path, file.info(path)$size, useBytes = TRUE)
    restored <- sub(new_assignment, legacy_assignment, bytes, fixed = TRUE)
    if (!identical(digest::digest(restored, serialize = FALSE, algo = "sha256"), old_hashes[[path]])) stop("The driver changed beyond the isolated final-sampler layout fix: ", path)
  } else if (path == "R/unified/families/exdqlm_multivar_direct.R") {
    bytes <- readChar(path, file.info(path)$size, useBytes = TRUE)
    addition <- paste(c(
      '      settings = settings, transfer_persistence = if (ppx > 0L) {',
      '        zeta <- match("zeta", native_names)',
      '        path <- as.numeric(model$GG[zeta, zeta, ])',
      '        if (any(!is.finite(path)) || any(path != path[1L])) stop("A single transfer persistence requires a finite constant historical transition", call. = FALSE)',
      '        tail(path, 1L)',
      '      } else NULL,',
      '      semantic_spec = spec, native_state_names = native_names,'), collapse = "\n")
    restored <- sub(addition, "      settings = settings, semantic_spec = spec, native_state_names = native_names,", bytes, fixed = TRUE)
    if (!identical(digest::digest(restored, serialize = FALSE, algo = "sha256"), old_hashes[[path]])) stop("State helper changed beyond the isolated persistence metadata field")
  } else if (!identical(current_hashes[[path]], old_hashes[[path]])) stop("Inference source changed: ", path)
}
# Import only the extraction utility; its separate deterministic/statistical suite
# is run independently and does not load a fitting driver.
for (expr in parse("tests/R/test_direct_multivar_sampling.R")) {
  if (is.call(expr) && is.symbol(expr[[1L]]) && as.character(expr[[1L]]) %in% c("<-", "=") && identical(expr[[2L]], as.name("extract_sampler"))) eval(expr)
}
file.symlink(file.path(old, "fixture"), file.path(out, "fixture"))
file.copy(file.path(old, "test_contract.json"), file.path(out, "test_contract.json"))
jsonlite::write_json(as.list(current_hashes), file.path(out, "source_hashes.json"), auto_unbox = TRUE, pretty = TRUE)
cases <- c("drop_al", "drop_exal", "keep_al", "keep_exal", "keep_exal_q05", "drop_al_q95")
receipts <- list()
for (case in cases) {
  from <- file.path(old, case); to <- file.path(out, case); dir.create(to)
  cap <- readRDS(file.path(from, "after_sampling.rds")); J <- length(cap$new.theta.out$sm_ens)
  old_cube <- cap$local_scope$result_forecast[[J]]$samp_theta
  d <- dim(old_cube); stopifnot(length(d) == 3L)
  e <- new.env(parent = baseenv()); e$DISC_DIRECT_DIM <- length(cap$new.theta.out$direct_regression_metadata$settings$feature_names)
  lead <- 0L
  e$mvrnorm <- function(n, mu, Sigma) {
    lead <<- lead + 1L
    stopifnot(n == d[3L], length(mu) == d[1L])
    matrix(old_cube[, lead, ], nrow = n, ncol = length(mu))
  }
  driver <- if (startsWith(case, "keep")) "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r" else "DISC_Optimal_Synth_Ranges_W.r"
  sampler <- extract_sampler(driver, e)
  corrected <- sampler(cap$new.theta.out$sm_ens[[J]], cap$new.theta.out$sC_ens[[J]], d[3L])
  for (tt in seq_len(d[2L])) {
    expected <- t(matrix(old_cube[, tt, ], nrow = d[3L], ncol = d[1L]))
    stopifnot(identical(as.numeric(corrected[, tt, ]), as.numeric(expected)),
      identical(sort(as.numeric(corrected[, tt, ])), sort(as.numeric(old_cube[, tt, ]))))
  }
  cap$local_scope$result_forecast[[J]]$samp_theta <- corrected
  meta <- cap$new.theta.out$direct_regression_metadata
  zeta <- match("zeta", meta$native_state_names)
  lambda_path <- as.numeric(cap$GG[zeta, zeta, ])
  stopifnot(all(is.finite(lambda_path)), all(lambda_path == lambda_path[1L]))
  meta$transfer_persistence <- tail(lambda_path, 1L)
  cap$new.theta.out$direct_regression_metadata <- meta
  cap$local_scope$new.theta.out$direct_regression_metadata <- meta
  cap$local_scope$DISC_DIRECT_METADATA <- meta
  saved <- list.files(from, pattern = "_direct_v1\\.RData$", full.names = TRUE)
  stopifnot(length(saved) == 1L)
  restored <- new.env(parent = baseenv()); objects <- load(saved, restored)
  key <- grep("^samp\\.theta_ens_", objects, value = TRUE); stopifnot(length(key) == 1L)
  ensemble <- get(key, restored); ensemble[[J]]$samp_theta <- corrected; assign(key, ensemble, restored)
  metadata_key <- grep("^direct_regression_metadata_", objects, value = TRUE)
  theta_key <- grep("^new\\.theta\\.out_", objects, value = TRUE)
  stopifnot(length(metadata_key) == 1L, length(theta_key) == 1L)
  assign(metadata_key, meta, restored)
  theta_saved <- get(theta_key, restored); theta_saved$direct_regression_metadata <- meta; assign(theta_key, theta_saved, restored)
  cap$local_scope[[metadata_key]] <- meta
  cap$local_scope[[theta_key]] <- theta_saved
  if (key %in% names(cap$local_scope)) cap$local_scope[[key]] <- ensemble
  saveRDS(cap, file.path(to, "after_sampling.rds"))
  save(list = objects, file = file.path(to, basename(saved)), envir = restored)
  roundtrip <- new.env(parent = baseenv())
  load(file.path(to, basename(saved)), roundtrip)
  stopifnot(identical(get(key, roundtrip)[[J]]$samp_theta, corrected),
    identical(readRDS(file.path(to, "after_sampling.rds"))$local_scope$result_forecast[[J]]$samp_theta, corrected))
  for (file in c("loop_exit.rds", "initialization.rds", "adapter_manifest.json", "evidence.json", "direct_tail_contract.json")) {
    if (file.exists(file.path(from, file))) file.copy(file.path(from, file), file.path(to, file))
  }
  # The archived fitting manifest stays unchanged; this receipt gives the exact
  # additional sampling-source transformation rather than attributing a new fit.
  record <- list(case = case, scope = "same numeric fitted states and Gaussian variates; corrected final-segment layout plus actual-transition persistence metadata",
    metadata_only_enrichment = "transfer_persistence from the actual constant historical zeta transition", transfer_persistence = meta$transfer_persistence,
    inference_driver_sha256 = old_hashes[[driver]], sampling_driver_sha256 = current_hashes[[driver]],
    inference_capture_sha256 = digest::digest(file = file.path(from, "loop_exit.rds"), algo = "sha256"),
    sampling_replay_capture_sha256 = digest::digest(file = file.path(to, "after_sampling.rds"), algo = "sha256"),
    draws = d[3L], state_dim = d[1L], horizon = d[2L], new_random_draws = 0L, new_fits = 0L)
  jsonlite::write_json(record, file.path(to, "sampling_layout_replay.json"), auto_unbox = TRUE, pretty = TRUE)
  receipts[[case]] <- record
  cat("PASS actual direct-only sampler layout replay/save/readback: ", case, "\n", sep = "")
}
jsonlite::write_json(list(status = "passed", cases = receipts, changed_scope = "isolated sampler layout plus metadata-only persistence field",
  reconstructed_old_driver_bytes_match = TRUE, no_inference_or_latent_parameters_changed = TRUE),
  file.path(out, "sampling_layout_replay_receipt.json"), auto_unbox = TRUE, pretty = TRUE)
