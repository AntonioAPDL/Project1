#!/usr/bin/env Rscript
# Independent exact replay comparison. Sourcing defines helpers only; no fits.
# CLI: --kind gaussian|quantile --baseline DIR --candidate DIR --output NEW
#      --baseline-root SCIENTIFIC_ROOT --candidate-root SCIENTIFIC_ROOT
# Source changes are separately recorded and verified in each selected root.
# No scientific factor field or function body is silently removed or tolerated.

amoc_hash <- function(path) digest::digest(file = path, algo = "sha256")
amoc_row <- function(id, ok, detail, metrics = list(), scope = "exact_saved_output_comparison") {
  row <- list(id = id, status = if (isTRUE(ok)) "pass" else "fail", scope = scope, detail = detail)
  if (length(metrics)) row$metrics <- metrics
  row
}

amoc_compare <- function(baseline, candidate, path = "payload") {
  rows <- list()
  add <- function(id, ok, detail, metrics = list()) rows[[length(rows) + 1L]] <<- amoc_row(id, ok, detail, metrics)
  walk <- function(a, b, key) {
    attr_ok <- identical(attributes(a), attributes(b)); type_ok <- identical(typeof(a), typeof(b))
    if (is.numeric(a) && is.numeric(b)) {
      shape_ok <- identical(length(a), length(b)) && identical(dim(a), dim(b))
      finite <- if (shape_ok) is.finite(a) & is.finite(b) else logical()
      nonfinite_ok <- shape_ok && identical(is.na(a), is.na(b)) && identical(is.nan(a), is.nan(b)) &&
        identical(is.infinite(a), is.infinite(b)) && identical(sign(a[is.infinite(a)]), sign(b[is.infinite(b)]))
      delta <- if (shape_ok) abs(as.numeric(a)[finite] - as.numeric(b)[finite]) else numeric()
      overflow <- sum(!is.finite(delta))
      safe_max <- function(x) if (!length(x)) 0 else if (any(!is.finite(x))) NULL else max(x)
      ref <- if (shape_ok) as.numeric(a)[finite] else numeric()
      add(key, identical(a, b), "Exact numeric content, storage type, attributes and nonfinite pattern",
        list(exact = identical(a, b), storage_type_equal = type_ok, attributes_equal = attr_ok,
          shape_equal = shape_ok, nonfinite_pattern_equal = nonfinite_ok,
          baseline_length = length(a), candidate_length = length(b),
          max_absolute_error = safe_max(delta), max_relative_error = safe_max(delta / pmax(abs(ref), .Machine$double.eps)),
          max_scaled_error = safe_max(delta / (1 + abs(ref))), overflowing_difference_count = overflow))
    } else if (is.list(a) && is.list(b) && !is.object(a) && !is.object(b)) {
      add(paste0(key, "/structure"), attr_ok && type_ok && identical(length(a), length(b)),
        "Exact list membership, order, names and attributes", list(attributes_equal = attr_ok, storage_type_equal = type_ok))
      if (identical(length(a), length(b)) && identical(names(a), names(b))) for (i in seq_along(a)) {
        label <- if (is.null(names(a)) || !nzchar(names(a)[i])) as.character(i) else names(a)[i]
        walk(a[[i]], b[[i]], paste0(key, "/", label))
      }
    } else if (is.list(a) && is.list(b)) {
      # Preserve classed factors/data.frames; recurse without discarding class attributes.
      add(paste0(key, "/structure"), attr_ok && type_ok && identical(length(a), length(b)),
        "Exact classed-list membership and attributes", list(attributes_equal = attr_ok, storage_type_equal = type_ok))
      if (identical(length(a), length(b)) && identical(names(a), names(b))) for (i in seq_along(a)) {
        label <- if (is.null(names(a)) || !nzchar(names(a)[i])) as.character(i) else names(a)[i]
        walk(a[[i]], b[[i]], paste0(key, "/", label))
      }
    } else {
      add(key, identical(a, b), "Exact nonnumeric content; closures/environments are not broadly stripped",
        list(exact = identical(a, b), storage_type_equal = type_ok, attributes_equal = attr_ok,
             baseline_type = typeof(a), candidate_type = typeof(b)))
    }
  }
  walk(baseline, candidate, path)
  rows
}

amoc_path_keys <- function() c("QUANTILE_SYNTHETIC_MANIFEST", "UNIV_PARAMETERS_TXT", "UNIV_USGS_DAILY_CSV", "UNIV_RETROS_CSV",
  "UNIV_COV1_ELI_CSV", "UNIV_COV2_ONI_CSV", "UNIV_NWS_FORECAST_CSV", "UNIV_GLOFAS_FORECAST_CSV",
  "UNIV_PPT_CSV", "UNIV_SOIL_CSV", "UNIV_PCA_CSV", "UNIFIED_COVARIATE_FEATURES_CSV", "UNIFIED_UNIV_RDATA_OUT",
  "DISC_W_PARAMETERS_PATH", "DISC_W_COV1_PATH", "DISC_W_COV2_PATH", "DISC_W_NWS_PATH", "DISC_W_GLOFAS_PATH",
  "DISC_W_PRISM_PATH", "DISC_W_SOIL_PATH", "DISC_W_PCA_PATH", "DISC_W_RETROS_PATH", "DISC_W_OUTPUT_DIR",
  "parameters_path", "cov_1_eli_path", "cov_2_oni_path", "nws_forecast_path", "glofas_forecast_path",
  "prism_ppt_path", "soil_moisture_path", "pca_components_path", "retros_path", "output_dir", "feature_path",
  "file_path", "csv_file_path", "components_file_path", "data_path", "dir_path", "out_dir")

amoc_rebase <- function(x, roots, path = "") {
  # Rebase declared path fields only; arbitrary strings and scientific hashes remain exact.
  keys <- strsplit(path, "/", fixed = TRUE)[[1L]]
  approved <- length(keys) && tail(keys, 1L) %in% amoc_path_keys()
  if (is.character(x) && approved) {
    for (name in names(roots)) {
      root <- roots[[name]]
      hit <- !is.na(x) & (x == root | startsWith(x, paste0(root, "/")))
      x[hit] <- paste0("<", name, ">", substring(x[hit], nchar(root) + 1L))
    }
    return(x)
  }
  if (is.list(x)) for (i in seq_along(x)) {
    name <- if (is.null(names(x))) as.character(i) else names(x)[i]
    x[i] <- list(amoc_rebase(x[[i]], roots, paste0(path, "/", name)))
  }
  x
}

amoc_quantile_top <- function() c("TT", "TT_sub", "J", "p", "ppx", "iter", "max_iter", "gamsig_update_iters", "FLAG",
  "ELBO", "seq.elbo", "new.theta.out", "new.gamsig.out", "new.uts.out", "new.sts.out", "new.uts.out_f", "new.sts.out_f",
  "new.covs_list", "GG", "FF", "X", "X_f", "ranges", "num_mem", "delta", ".Random.seed", "rng_kind",
  "native_rng_states", "scale_factor_captures")
amoc_compact_names <- function() c("ranges", "num_mem", "y", "PriorGamma", "PriorSigma", "samp.gamma", "samp.sigma",
  "samp.sts", "samp.uts", "samp.sts_ens", "samp.uts_ens", "result", "result_retro", "result_forecast")

amoc_compare_quantile <- function(a, b, roots_a, roots_b, phase, mode_a = "full", mode_b = "full", route = "U") {
  rows <- list(); required <- amoc_quantile_top()
  present <- all(required %in% names(a)) && all(required %in% names(b)) && is.list(a$local_scope) && is.list(b$local_scope)
  rows[[1L]] <- amoc_row(paste0(phase, "/required_capture_fields"), present, "All fixed scientific/RNG capture fields are required")
  if (!present) return(rows)
  unknown_a <- setdiff(names(a), c(required, "local_scope", "effective_environment", "effective_policy"))
  unknown_b <- setdiff(names(b), c(required, "local_scope", "effective_environment", "effective_policy"))
  rows[[length(rows) + 1L]] <- amoc_row(paste0(phase, "/closed_capture_fields"), !length(unknown_a) && !length(unknown_b),
    "Unclassified added top-level capture fields need explicit review", list(baseline_unknown = as.list(unknown_a), candidate_unknown = as.list(unknown_b)))
  rows <- c(rows, amoc_compare(a[required], b[required], paste0(phase, "/scientific")))
  for (key in c("effective_environment", "effective_policy")) {
    if (!is.list(a[[key]]) || !is.list(b[[key]])) rows[[length(rows) + 1L]] <- amoc_row(paste0(phase, "/", key), FALSE, "Effective settings are required")
    else rows <- c(rows, amoc_compare(amoc_rebase(a[[key]], roots_a), amoc_rebase(b[[key]], roots_b), paste0(phase, "/", key)))
  }
  sampled <- c("samp.gamma", "samp.sigma", "samp.sts", "samp.uts", if (route == "U") "result" else c("samp.sts_ens", "samp.uts_ens", "result_retro", "result_forecast"))
  if (phase == "after_sampling") rows[[length(rows) + 1L]] <- amoc_row(paste0(phase, "/required_sampled_arrays"),
    all(sampled %in% names(a$local_scope)) && all(sampled %in% names(b$local_scope)) &&
      all(vapply(a$local_scope[sampled], function(x) !is.null(x), FALSE)) && all(vapply(b$local_scope[sampled], function(x) !is.null(x), FALSE)),
    "Actual source/latent/state draws must be retained; factor summaries alone are insufficient")
  if (mode_a == "full" && mode_b == "full") {
    rows <- c(rows, amoc_compare(amoc_rebase(a$local_scope, roots_a), amoc_rebase(b$local_scope, roots_b), paste0(phase, "/full_local_scope")))
  } else {
    allowed <- amoc_compact_names()
    compact_valid <- (mode_a != "compact" || all(names(a$local_scope) %in% allowed)) && (mode_b != "compact" || all(names(b$local_scope) %in% allowed))
    rows[[length(rows) + 1L]] <- amoc_row(paste0(phase, "/declared_compact_scope"), compact_valid,
      "Only the adapter's explicit fourteen-name compact forensic projection is allowed",
      list(baseline_mode = mode_a, candidate_mode = mode_b,
        baseline_full_only = as.list(setdiff(names(a$local_scope), allowed)), candidate_full_only = as.list(setdiff(names(b$local_scope), allowed))))
    na <- intersect(allowed, names(a$local_scope)); nb <- intersect(allowed, names(b$local_scope))
    rows <- c(rows, amoc_compare(a$local_scope[na], b$local_scope[nb], paste0(phase, "/compact_local_scope")))
  }
  rows
}

amoc_read_json <- function(path, register = NULL) {
  if (!is.null(register)) register(path)
  jsonlite::read_json(path, simplifyVector = FALSE)
}
amoc_source_check <- function(root, hashes, register = NULL) {
  if (!length(hashes) || is.null(names(hashes))) return(FALSE)
  all(vapply(names(hashes), function(relative) {
    if (startsWith(relative, "/") || ".." %in% strsplit(relative, "/", fixed = TRUE)[[1L]]) return(FALSE)
    path <- file.path(root, relative)
    if (file.exists(path) && !is.null(register)) register(path)
    file.exists(path) && identical(amoc_hash(path), hashes[[relative]])
  }, FALSE))
}

amoc_find_receipt <- function(out, register = NULL) {
  parent <- out
  for (i in seq_len(9L)) {
    directory <- file.path(parent, "attempts")
    if (dir.exists(directory)) {
      paths <- list.files(directory, pattern = "^receipt\\.json$", recursive = TRUE, full.names = TRUE)
      found <- lapply(paths, function(path) {
        z <- amoc_read_json(path)
        command <- unlist(z$command)
        expected <- z$expected_artifact
        producer <- any(basename(command) %in% c("run_quantile_audit_integration.R", "run_all_model_quantile_benchmark.R"))
        if (producer && (out %in% command || (!is.null(expected) && startsWith(expected, paste0(out, "/"))))) list(path = path, value = amoc_read_json(path, register)) else NULL
      })
      found <- Filter(Negate(is.null), found)
      if (length(found) != 1L) stop("Require exactly one matching immutable supervisor receipt for ", out)
      return(found[[1L]])
    }
    next_parent <- dirname(parent); if (identical(next_parent, parent)) break; parent <- next_parent
  }
  stop("No matching supervisor receipt for quantile capture: ", out)
}

amoc_quantile_sources <- function(dependencies, root) {
  # New supervisor receipts keep controller keys relative, but external selected
  # source checkouts have absolute keys. Never substitute the controller's source
  # bytes for the actually selected scientific version.
  absolute <- startsWith(names(dependencies), paste0(root, "/"))
  if (any(absolute)) {
    selected <- dependencies[absolute]
    names(selected) <- substring(names(selected), nchar(root) + 2L)
  } else selected <- dependencies[!startsWith(names(dependencies), "/")]
  science <- names(selected)[grepl("^(OptimalModelSLexAL\\.r|DISC_Optimal_Synth_Ranges_W.*\\.r|.*kalman.*\\.cpp|sampling.*\\.cpp|R/disc_w/.*|R/unified/families/.*|R/unified/univar_legacy_scale_contract\\.R|R/unified/utils_scale\\.R|R/model_audit/quantile_(driver_hooks|factor_engine|stable_moments|structured_candidate|factor_initialization)\\.R)$", names(selected))]
  list(scientific = selected[science], recorded_dependencies = dependencies,
       ownership = if (any(absolute)) "selected_absolute_scientific_root" else "relative_historical_source_snapshot")
}

amoc_quantile_provenance <- function(out, root, register = NULL) {
  adapter <- amoc_read_json(file.path(out, "adapter_manifest.json"), register)
  receipt <- amoc_find_receipt(out, register)
  source <- amoc_quantile_sources(receipt$value$dependencies$sources, root)
  original <- basename(adapter$original)
  valid <- identical(receipt$value$status, "process_completed") && isTRUE(receipt$value$sources_unchanged) &&
    isTRUE(receipt$value$protected_unchanged) && identical(amoc_hash(file.path(root, original)), adapter$original_sha256) &&
    amoc_source_check(root, source$scientific, register)
  list(valid = valid, adapter = adapter, supervisor_receipt = receipt$path,
       scientific_source_sha256 = source$scientific, recorded_dependencies = source$recorded_dependencies,
       source_ownership = source$ownership)
}

amoc_expected_ids <- function(baselineOUT, kind, expected_candidate_mode, expected_capture_scope) {
  # Independent release register: membership is generated from the immutable
  # BASELINE and caller-declared scope, never from candidate rows or contents.
  out <- normalizePath(baselineOUT, mustWork = TRUE)
  if (!kind %in% c("gaussian", "quantile") || !expected_candidate_mode %in% c("capture", "profile", "timing"))
    stop("Unknown baseline contract kind or candidate mode")
  files <- list(); track <- function(path) files[[path]] <<- amoc_hash(path)
  read_rds <- function(path) { track(path); readRDS(path) }
  rows <- list()
  fixed <- function(id) rows[[length(rows) + 1L]] <<- amoc_row(id, TRUE, "Caller-declared baseline release gate")
  if (kind == "gaussian") {
    wanted <- if (expected_candidate_mode == "timing") "final" else "full"
    if (!identical(expected_capture_scope, wanted)) stop("Gaussian scope must be full for capture/profile or final for timing")
    receipt <- amoc_read_json(file.path(out, "receipt.json"), track)
    if (!length(receipt$results)) stop("Baseline Gaussian repeats are missing")
    fixed("gaussian/source_identity"); fixed("gaussian/workload")
    for (i in seq_along(receipt$results)) {
      prefix <- sprintf("repeat_%02d", i)
      path <- file.path(out, prefix, "scientific_payload.rds")
      if (!identical(amoc_hash(path), receipt$results[[i]]$scientific_payload_sha256)) stop("Baseline Gaussian payload hash differs from its receipt")
      fixed(paste0(prefix, "/payload_identity"))
      payload <- read_rds(path)
      rows <- c(rows, amoc_compare(payload, payload, paste0(prefix, "/scientific_payload")))
      trajectory <- file.path(out, prefix, "sweep_trajectory.rds")
      if (expected_capture_scope == "full") {
        if (!file.exists(trajectory)) stop("Full trajectory contract needs a retained baseline trajectory")
        x <- read_rds(trajectory)
        rows <- c(rows, amoc_compare(x, x, paste0(prefix, "/sweep_trajectory")))
      } else {
        if (file.exists(trajectory)) track(trajectory)
        fixed(paste0(prefix, "/trajectory_scope"))
      }
    }
  } else {
    if (!expected_capture_scope %in% c("full", "compact")) stop("Quantile scope must be full or compact")
    adapter <- amoc_read_json(file.path(out, "adapter_manifest.json"), track)
    route <- if (basename(adapter$original) == "OptimalModelSLexAL.r") "U" else "M"
    mode <- "full"
    if (file.exists(file.path(out, "timings.json"))) mode <- amoc_read_json(file.path(out, "timings.json"), track)$capture_mode
    if (!mode %in% c("full", "compact")) stop("Baseline capture mode is unclassified")
    if (expected_capture_scope == "full" && mode != "full") stop("A compact baseline cannot establish full forensic equivalence")
    fixed("quantile/source_identity"); fixed("quantile/fixture_identity")
    for (phase in c("initialization", "loop_exit", "after_sampling")) {
      a <- read_rds(file.path(out, paste0(phase, ".rds"))); b <- a
      if (expected_capture_scope == "compact") b$local_scope <- b$local_scope[intersect(amoc_compact_names(), names(b$local_scope))]
      rows <- c(rows, amoc_compare_quantile(a, b, character(), character(), phase, mode, expected_capture_scope, route))
    }
  }
  fixed("comparison/inputs_unchanged")
  if (any(!vapply(rows, function(row) identical(row$status, "pass"), FALSE))) stop("Baseline cannot establish the declared comparison contract")
  ids <- vapply(rows, `[[`, "", "id")
  if (anyDuplicated(ids)) stop("Baseline comparison IDs are not unique")
  attr(ids, "baseline_files") <- files
  attr(ids, "comparison_scope") <- list(kind = kind, candidate_mode = expected_candidate_mode, capture_scope = expected_capture_scope)
  ids
}

amoc_main <- function(args = commandArgs(TRUE)) {
  keys <- c("kind", "baseline", "candidate", "output", "baseline-root", "candidate-root")
  if (!length(args) || length(args) %% 2L || any(!startsWith(args[seq(1L, length(args), 2L)], "--"))) stop("Require paired comparison CLI fields")
  names0 <- sub("^--", "", args[seq(1L, length(args), 2L)])
  if (!all(keys %in% names0) || any(!names0 %in% c(keys, "contract", "case-id")) || anyDuplicated(names0)) stop("Unknown, missing or duplicate CLI fields")
  if (xor("contract" %in% names0, "case-id" %in% names0)) stop("--contract and --case-id must be supplied together")
  spec <- as.list(setNames(args[seq(2L, length(args), 2L)], names0)); if (!spec$kind %in% c("gaussian", "quantile")) stop("Unknown comparison kind")
  self <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  bootstrap <- dirname(dirname(normalizePath(self)))
  guards <- new.env(parent = baseenv()); sys.source(file.path(bootstrap, "R/model_audit/all_model_optimization_guards.R"), guards)
  aout <- normalizePath(spec$baseline, mustWork = TRUE); bout <- normalizePath(spec$candidate, mustWork = TRUE)
  if (identical(aout, bout)) stop("Baseline and candidate must be separate saved-output directories")
  aroot <- normalizePath(spec[["baseline-root"]], mustWork = TRUE); broot <- normalizePath(spec[["candidate-root"]], mustWork = TRUE)
  output <- guards$amo_guard_output(spec$output, bootstrap, c(aout, bout, aroot, broot))$output_dir
  dir.create(output, recursive = TRUE)
  rows <- list(); inputs <- list(); provenance <- list(); comparison_complete <- FALSE
  track <- function(path) {
    hash <- amoc_hash(path)
    if (!is.null(inputs[[path]]) && !identical(inputs[[path]], hash)) stop("An input changed between reads: ", path)
    inputs[[path]] <<- hash
  }
  read_rds <- function(path) { track(path); readRDS(path) }
  record <- function(id, ok, detail, metrics = list()) rows[[length(rows) + 1L]] <<- amoc_row(id, ok, detail, metrics)
  release <- NULL
  tryCatch({
    if (!is.null(spec$contract)) {
      contract_doc <- amoc_read_json(spec$contract, track)
      release <- contract_doc$contracts[[spec[["case-id"]]]]
      if (is.null(release) || !identical(release$kind, spec$kind) ||
          !identical(normalizePath(release$baselineOUT, mustWork = TRUE), aout) ||
          !identical(normalizePath(release$baseline_root, mustWork = TRUE), aroot)) stop("Independent contract does not match this baseline/kind/root")
      for (path in names(release$baseline_files)) {
        track(path)
        if (!identical(inputs[[path]], release$baseline_files[[path]])) stop("Contract baseline bytes changed: ", path)
      }
    }
    if (spec$kind == "gaussian") {
      ra <- amoc_read_json(file.path(aout, "receipt.json"), track); rb <- amoc_read_json(file.path(bout, "receipt.json"), track)
      if (!is.null(release) && !identical(rb$spec$mode, release$candidate_mode)) stop("Candidate Gaussian mode differs from the independent contract")
      provenance <- list(baseline = ra, candidate = rb)
      record("gaussian/source_identity", amoc_source_check(aroot, ra$source_sha256, track) && amoc_source_check(broot, rb$source_sha256, track), "Each scientific source register matches its selected source root; source changes are recorded separately")
      work <- function(r) r$spec[c("route", "backend", "sweeps", "repeats", "seed", "draws", "model")]
      record("gaussian/workload", identical(work(ra), work(rb)) && identical(ra$guard$manifest_sha256, rb$guard$manifest_sha256) &&
        identical(ra$guard$consumed_sha256, rb$guard$consumed_sha256), "Exact fixture bytes, route/backend, sweeps, draws, seeds and repeats")
      if (length(ra$results) != length(rb$results) || !length(ra$results)) stop("Gaussian repeat sets differ or are empty")
      for (i in seq_along(ra$results)) {
        rel <- sprintf("repeat_%02d", i); pa <- file.path(aout, rel, "scientific_payload.rds"); pb <- file.path(bout, rel, "scientific_payload.rds")
        record(paste0(rel, "/payload_identity"), identical(amoc_hash(pa), ra$results[[i]]$scientific_payload_sha256) && identical(amoc_hash(pb), rb$results[[i]]$scientific_payload_sha256), "Payload bytes match their producer receipt")
        rows <- c(rows, amoc_compare(read_rds(pa), read_rds(pb), paste0(rel, "/scientific_payload")))
        ta <- file.path(aout, rel, "sweep_trajectory.rds"); tb <- file.path(bout, rel, "sweep_trajectory.rds")
        if (file.exists(ta) && file.exists(tb)) rows <- c(rows, amoc_compare(read_rds(ta), read_rds(tb), paste0(rel, "/sweep_trajectory")))
        else record(paste0(rel, "/trajectory_scope"), identical(ra$spec$mode, "timing") || identical(rb$spec$mode, "timing"),
          "Timing mode omits forensic trajectories: final-payload comparison does not establish trajectory equality",
          list(baseline_present = file.exists(ta), candidate_present = file.exists(tb), trajectory_equivalence_assessed = FALSE))
      }
    } else {
      qa <- amoc_quantile_provenance(aout, aroot, track); qb <- amoc_quantile_provenance(bout, broot, track); provenance <- list(baseline = qa, candidate = qb)
      record("quantile/source_identity", qa$valid && qb$valid, "Actual scientific source bytes and immutable completed supervisor receipts match the selected roots")
      record("quantile/fixture_identity", identical(qa$adapter$fixture_sha256, qb$adapter$fixture_sha256) &&
        identical(basename(qa$adapter$original), basename(qb$adapter$original)), "Exact fixture bytes and model route; realized work/settings are independently compared inside each capture")
      mode <- function(out) {
        path <- file.path(out, "timings.json")
        if (!file.exists(path)) return("full")
        value <- amoc_read_json(path, track)$capture_mode
        if (!value %in% c("full", "compact")) stop("Capture mode must be explicitly full or compact")
        value
      }
      ma <- mode(aout); mb <- mode(bout)
      if (!is.null(release)) {
        declared <- amoc_read_json(file.path(bout, "timings.json"), track)
        if (!identical(declared$mode, release$candidate_mode) || !identical(mb, release$capture_scope)) stop("Candidate quantile timing/capture mode differs from the independent contract")
      }
      for (phase in c("initialization", "loop_exit", "after_sampling")) {
        a <- read_rds(file.path(aout, paste0(phase, ".rds"))); b <- read_rds(file.path(bout, paste0(phase, ".rds")))
        roots <- function(x, out, root) {
          path <- x$effective_environment$UNIV_RETROS_CSV
          if (is.null(path)) path <- x$effective_environment$DISC_W_RETROS_PATH
          c(RUN = out, SOURCE = root, FIXTURE = dirname(path))
        }
        route <- if (basename(qa$adapter$original) == "OptimalModelSLexAL.r") "U" else "M"
        rows <- c(rows, amoc_compare_quantile(a, b, roots(a, aout, aroot), roots(b, bout, broot), phase, ma, mb, route))
      }
    }
    comparison_complete <- TRUE
  }, error = function(error) record("comparison/execution", FALSE, conditionMessage(error)))
  preserved <- all(vapply(names(inputs), function(path) identical(amoc_hash(path), inputs[[path]]), FALSE))
  record("comparison/inputs_unchanged", preserved, "Every consumed RDS is hashed before reading and rechecked after comparison", list(input_count = length(inputs)))
  document <- list(schema_version = 1L, kind = paste0("exact_", spec$kind, "_output_comparison"), rows = rows,
    metadata = list(configuration = spec, input_sha256 = inputs, provenance = provenance,
      comparison_complete = comparison_complete, exact_default = TRUE,
      scientific_payload_exclusions = "none; only declared input/output/source path fields are rebased",
      compact_scope = as.list(amoc_compact_names())))
  evidence <- file.path(output, "evidence.json")
  jsonlite::write_json(document, evidence, auto_unbox = TRUE, pretty = TRUE, null = "null", na = "null", digits = 17)
  required <- if (is.null(release)) vapply(rows, `[[`, "", "id") else unlist(release$required_case_ids, use.names = FALSE)
  contract <- file.path(output, "required_case_ids.json"); jsonlite::write_json(as.list(required), contract, auto_unbox = FALSE, pretty = TRUE)
  # The complete computed case register is retained. A caller's release contract
  # must additionally require the intended kind/phases/repeats, never only exit0.
  passed <- comparison_complete && preserved && all(vapply(rows, function(row) identical(row$status, "pass"), FALSE))
  if (!passed) quit(save = "no", status = 1L)
  python <- Sys.which("python3"); if (!nzchar(python)) stop("python3 is required for the closed evidence schema gate")
  code <- paste("import sys; sys.path.insert(0,sys.argv[1]);",
    "from all_model_optimization_evidence import load_evidence,validate_evidence;",
    "validate_evidence(load_evidence(sys.argv[2]),load_evidence(sys.argv[3]))")
  status <- system2(python, vapply(c("-c", code, file.path(bootstrap, "scripts"), evidence, contract), shQuote, ""),
    stdout = file.path(output, "closed_schema_stdout.log"), stderr = file.path(output, "closed_schema_stderr.log"))
  if (!identical(as.integer(status), 0L)) stop("The closed evidence schema gate failed")
  invisible(document)
}

if (sys.nframe() == 0L) amoc_main()
