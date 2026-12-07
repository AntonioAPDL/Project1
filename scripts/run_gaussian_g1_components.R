#!/usr/bin/env Rscript
# Allocation-only G1 witness. Defines functions when sourced by its contract
# tests. The central supervisor alone schedules numerical execution.

g1_parse <- function(args) {
  if (length(args) != 3L) stop("Usage: run_gaussian_g1_components.R SCIENTIFIC_ROOT NEW_OUT VERIFIED_48_ROW_FIXTURE", call. = FALSE)
  list(root = normalizePath(args[1L], mustWork = TRUE), out = normalizePath(args[2L], mustWork = FALSE),
    fixture = normalizePath(args[3L], mustWork = TRUE), sizes = c(48L, 128L, 512L), pairs = 5L, seed = 20261206L)
}

g1_retained <- c("Q_hist", "terminal_mean", "terminal_cov", "loglik")
g1_context_fields <- c("hist_dim", "m0", "C0", "hist_obs", "hist_discount", "hist_G_list")

g1_compare <- function(full, reduced, rng_before, rng_after_full, rng_after_reduced) {
  flags <- c(return_names = identical(names(full), names(reduced)),
    required_names = all(c(g1_retained, "filter_mean", "filter_cov") %in% names(full)),
    retained_fields = identical(full[g1_retained], reduced[g1_retained]),
    full_mean_matrix = is.matrix(full$filter_mean), full_cov_array = length(dim(full$filter_cov)) == 3L,
    reduced_mean_null = is.null(reduced$filter_mean), reduced_cov_null = is.null(reduced$filter_cov),
    full_rng_unchanged = identical(rng_before, rng_after_full),
    reduced_rng_unchanged = identical(rng_before, rng_after_reduced))
  list(pass = all(flags), flags = as.list(flags),
    full_return_bytes = as.numeric(utils::object.size(full)), reduced_return_bytes = as.numeric(utils::object.size(reduced)),
    retained_array_bytes = as.numeric(utils::object.size(full$filter_mean)) + as.numeric(utils::object.size(full$filter_cov)),
    theoretical_numeric_array_bytes = 8 * length(full$filter_mean) + 8 * length(full$filter_cov))
}

g1_pair_times <- function(fn, args, pairs = 5L) {
  if (length(pairs) != 1L || !is.finite(pairs) || pairs != 5 || pairs != as.integer(pairs))
    stop("The initial G1 protocol requires exactly five paired repetitions.", call. = FALSE)
  call <- function(retain) do.call(fn, c(args, list(retain_intermediates = retain)))
  before <- .Random.seed
  warm_full <- call(TRUE); warm_full_rng <- .Random.seed
  warm_reduced <- call(FALSE); warm_reduced_rng <- .Random.seed
  if (!g1_compare(warm_full, warm_reduced, before, warm_full_rng, warm_reduced_rng)$pass)
    stop("Warm full/reduced outputs or RNG differ.", call. = FALSE)
  time_one <- function(retain) {
    start <- proc.time(); value <- call(retain); elapsed <- proc.time() - start
    list(value = value, timing = list(elapsed_seconds = unname(elapsed[["elapsed"]]),
      user_seconds = unname(elapsed[["user.self"]]), system_seconds = unname(elapsed[["sys.self"]])), rng = .Random.seed)
  }
  times <- list(); exact <- TRUE
  for (i in seq_len(pairs)) {
    order <- if (i %% 2L) c("full", "reduced") else c("reduced", "full")
    values <- list()
    for (label in order) values[[label]] <- time_one(label == "full")
    check <- g1_compare(values$full$value, values$reduced$value, before, values$full$rng, values$reduced$rng)
    exact <- exact && check$pass && identical(values$full$value, warm_full) && identical(values$reduced$value, warm_reduced)
    times[[i]] <- list(pair = i, order = as.list(order), full = values$full$timing, reduced = values$reduced$timing)
  }
  a <- vapply(times, function(x) x$full$elapsed_seconds, numeric(1L))
  b <- vapply(times, function(x) x$reduced$elapsed_seconds, numeric(1L))
  ratios <- if (all(b > 0)) a / b else NULL
  list(all_pairs_exact = exact && identical(before, .Random.seed), pairs = times,
    full_median_seconds = stats::median(a), reduced_median_seconds = stats::median(b),
    full_range_seconds = range(a), reduced_range_seconds = range(b),
    pair_speed_ratios = ratios, median_pair_speed_ratio = if (is.null(ratios)) NULL else stats::median(ratios),
    scope = "Warm same-helper full/reduced calls; no forced GC or I/O inside timed calls; timer-resolution zeros are not speed evidence.")
}

g1_make_fixture <- function(out, n, start = as.Date("2010-01-01")) {
  if (!n %in% c(128L, 512L) || n != as.integer(n)) stop("Only the declared 128/512-row component expansions are supported.", call. = FALSE)
  if (file.exists(out) || dir.exists(out)) stop("Derived fixture must be fresh.", call. = FALSE)
  dir.create(out, recursive = TRUE)
  h <- 12L; short <- 8L; z <- seq_len(n + h) - 1L; t <- seq_len(n) - 1L
  dates <- seq(start, by = "day", length.out = n + h)
  flow <- function(x) 1.8 + .13 * sin(x / 6) + .04 * cos(x / 3) + .002 * x
  cov <- function(x) cbind(2 + .25 * sin(x / 5), .4 + .05 * cos(x / 7), .2 * sin(x / 9) + x * .002)
  write <- function(name, fields, ds, values) {
    x <- data.frame(ds, as.matrix(values), check.names = FALSE); names(x) <- fields
    utils::write.csv(x, file.path(out, name), row.names = FALSE, quote = TRUE)
  }
  write("retros.csv", c("Date", "USGS", "GloFAS", "NWS3.0"), dates[seq_len(n)],
    cbind(flow(t), flow(t) + .08 + .02 * sin(t), flow(t) - .04 + .03 * cos(t)))
  tf <- seq_len(h) - 1L; tn <- seq_len(short) - 1L
  write("glofas.csv", c("target_date", "member1", "member2", "member3"), dates[n + seq_len(h)],
    cbind(flow(n + tf) + .07 + .01 * tf, flow(n + tf) - .03 + .005 * tf, flow(n + tf) + .02))
  write("nws.csv", c("target_date", "member1", "member2"), dates[n + seq_len(short)],
    cbind(flow(n + tn) + .04, flow(n + tn) - .06))
  v <- cov(z); lagp <- vapply(1:3, function(k) cov(z - k)[, 1L], numeric(length(z)))
  lags <- vapply(1:3, function(k) cov(z - k)[, 2L], numeric(length(z)))
  write("features.csv", c("date", "PPT", "SOIL", "PCA", paste0("PPT_lag", 1:3), paste0("SOIL_lag", 1:3),
    "PPT_sq", "SOIL_sq", "PPT_x_SOIL"), dates, cbind(v, lagp, lags, v[, 1L]^2, v[, 2L]^2, v[, 1L] * v[, 2L]))
  files <- c("retros.csv", "nws.csv", "glofas.csv", "features.csv")
  sha <- stats::setNames(lapply(file.path(out, files), function(p) digest::digest(file = p, algo = "sha256")), files)
  jsonlite::write_json(list(kind = "deterministic_synthetic", seed = 20261206L, history_rows = as.integer(n),
    origin = as.character(dates[n]), forecast_horizons = c(h, short), members = c(3L, 2L), scale = "log1p_cms",
    files = sha, component_only = TRUE), file.path(out, "fixture_manifest.json"), pretty = TRUE, auto_unbox = TRUE)
  out
}

g1_main <- function(args = commandArgs(TRUE)) {
  old_warn <- getOption("warn"); options(warn = 2L)
  on.exit(options(warn = old_warn), add = TRUE)
  cfg <- g1_parse(args)
  self <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(self) != 1L) stop("Run the component protocol using Rscript.", call. = FALSE)
  harness <- dirname(dirname(normalizePath(self)))
  for (pkg in c("digest", "jsonlite")) if (!requireNamespace(pkg, quietly = TRUE)) stop("Missing ", pkg, call. = FALSE)
  source(file.path(harness, "R/model_audit/all_model_optimization_guards.R"), local = TRUE)
  source(file.path(harness, "R/model_audit/all_model_gaussian_benchmark.R"), local = TRUE)
  threads <- Sys.getenv(c("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
  if (any(threads != "1")) stop("Single-thread controls must be explicit at process launch.", call. = FALSE)
  paths <- function(fixture) stats::setNames(file.path(fixture, c("retros.csv", "nws.csv", "glofas.csv", "features.csv")),
    c("retros.csv", "nws.csv", "glofas.csv", "features.csv"))
  original <- jsonlite::read_json(file.path(cfg$fixture, "fixture_manifest.json"), simplifyVector = TRUE)
  if (!identical(as.integer(original$history_rows), 48L)) stop("Require the verified original 48-row fixture.", call. = FALSE)
  initial_guard <- amo_guard_inputs(file.path(cfg$fixture, "fixture_manifest.json"), paths(cfg$fixture), 48L,
    "2010-01-01", original$origin, cfg$out, "N-M-T0", repo_root = cfg$root, protected_roots = harness)
  dir.create(cfg$out, recursive = TRUE)
  rows <- list(); warnings <- character(); required <- character(); auxiliary <- character()
  flush <- function() jsonlite::write_json(list(schema_version = 1L, kind = "gaussian_G1_retention_components", rows = rows,
    metadata = list(full_data = FALSE, required_case_ids = as.list(required), auxiliary_case_ids = as.list(auxiliary),
      warnings = as.list(warnings), configuration = cfg)), file.path(cfg$out, "evidence.json"),
    pretty = TRUE, auto_unbox = TRUE, digits = 17, null = "null", na = "null")
  record <- function(id, status, detail, metrics, measured = FALSE) {
    if (measured) auxiliary <<- c(auxiliary, id) else required <<- c(required, id)
    rows[[length(rows) + 1L]] <<- list(id = id, status = status, scope = "bounded Gaussian historical helper allocation", detail = detail, metrics = metrics)
    flush()
  }
  ok <- FALSE
  on.exit(if (!ok) try(record("g1.execution", "fail", geterrmessage(), list(completed = FALSE)), silent = TRUE), add = TRUE)
  files <- c(agb_module_paths(cfg$root, "drop"), file.path(cfg$root, "R/model_audit/gaussian_reference.R"))
  before_hashes <- stats::setNames(vapply(files, agb_file_hash, character(1L)), files)
  e <- new.env(parent = globalenv()); for (path in files) sys.source(path, e)
  if (!"retain_intermediates" %in% names(formals(e$ndlm_exact_hist_forward_pass)) ||
      !identical(formals(e$ndlm_exact_hist_forward_pass)$retain_intermediates, TRUE))
    stop("The selected G1 implementation must expose retain_intermediates=TRUE; no function is rewritten by this harness.", call. = FALSE)
  record("g1.feature_contract", "pass", "Actual source has the explicit full-default retention API; this script changes no algorithm.",
    list(source_sha256 = as.list(before_hashes), initial_guard = initial_guard))
  inherited <- Sys.getenv(); inherited <- inherited[grepl("^NDLM_", names(inherited))]
  if (length(inherited)) Sys.unsetenv(names(inherited))
  fixtures <- list(`48` = cfg$fixture)
  for (n in c(128L, 512L)) fixtures[[as.character(n)]] <- g1_make_fixture(file.path(cfg$out, paste0("component_inputs_", n)), n)
  for (n in cfg$sizes) {
    fixture <- fixtures[[as.character(n)]]
    spec <- jsonlite::read_json(file.path(fixture, "fixture_manifest.json"), simplifyVector = TRUE)
    target <- file.path(cfg$out, paste0("N", n))
    guard <- amo_guard_inputs(file.path(fixture, "fixture_manifest.json"), paths(fixture), n, "2010-01-01", spec$origin,
      target, "N-M-T0", repo_root = cfg$root, protected_roots = harness)
    dir.create(target, recursive = TRUE)
    setting <- list(fixture = fixture, route = "drop", backend = "r", sweeps = 4L, draws = 64L)
    environment <- agb_environment(setting, spec$origin, target)
    environment[["NDLM_FORECAST_IW_EPSILON0"]] <- as.character(n)
    do.call(Sys.setenv, as.list(environment))
    cst <- e$ndlm_theory_constants(cfg$seed); inputs <- e$ndlm_theory_load_inputs(28L)
    if (!identical(as.integer(inputs$T), as.integer(n)) || !identical(cst$kalman_backend, "r")) stop("Actual loader dimensions/backend differ.", call. = FALSE)
    reg <- e$ndlm_exact_build_registry(inputs, cst)
    other <- cst; other$forecast_transfer_mode <- "keep"
    reg_keep <- e$ndlm_exact_build_registry(inputs, other)
    context_equal <- identical(reg[g1_context_fields], reg_keep[g1_context_fields])
    if (!context_equal) stop("Drop/keep history contexts differ; the deduplicated timing protocol is invalid.", call. = FALSE)
    record(paste0("g1.fixture_N", n), "pass", "Independent common guard verified derived CSV recipe before actual loader/constructor use; no fit is called.",
      list(guard = guard, history_rows = n, actual_dimension = reg$hist_dim, drop_keep_history_context_equal = context_equal,
        loader = "ndlm_theory_load_inputs", constructor = "ndlm_exact_build_registry"))
    args <- list(inputs = inputs, registry = reg, tau_by_source = c(usgs = 2, nws = 3, glofas = 5), constants = cst)
    RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(cfg$seed + n)
    rng <- .Random.seed
    full <- do.call(e$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = TRUE))); rng_full <- .Random.seed
    reduced <- do.call(e$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = FALSE))); rng_reduced <- .Random.seed
    comparison <- g1_compare(full, reduced, rng, rng_full, rng_reduced)
    if (n == 48L) comparison$default_api_exact <- identical(full, do.call(e$ndlm_exact_hist_forward_pass, args))
    passed <- comparison$pass && (is.null(comparison$default_api_exact) || comparison$default_api_exact) &&
      comparison$reduced_return_bytes < comparison$full_return_bytes && comparison$retained_array_bytes > 0
    record(paste0("g1.retention_N", n), if (passed) "pass" else "fail",
      "Required Q/terminal/loglik fields and RNG agree exactly; only the two requested historical arrays are omitted.", comparison)
    timing <- g1_pair_times(e$ndlm_exact_hist_forward_pass, args, cfg$pairs)
    record(paste0("g1.timing_N", n), if (timing$all_pairs_exact) "measured" else "fail",
      "Five warm alternating pairs; returned-object bytes measure retained R content, not process RSS or a production speedup.", timing, measured = TRUE)
    if (!identical(vapply(paths(fixture), agb_file_hash, character(1L)), unlist(guard$consumed_sha256)))
      stop("Synthetic fixture bytes changed during component execution.", call. = FALSE)
    saveRDS(list(inputs = inputs, registry = reg, constants = cst, full = full, reduced = reduced,
      comparison = comparison, timing = timing, rng = rng), file.path(target, "component_witness.rds"), version = 2L)
  }
  # Boundary checks use the pre-existing independent synthetic fixture builder;
  # these are direct helper cases, never extended CSV drivers or full fits.
  sys.source(file.path(cfg$root, "R/model_audit/gaussian_reference.R"), e)
  boundary_inputs <- e$model_audit_gaussian_inputs(); boundary_constants <- e$model_audit_gaussian_constants("drop", 2L)
  boundary_cases <- c("one_step", "missing_observations", "nondefault_stabilization")
  for (name in boundary_cases) {
    inputs <- boundary_inputs; cst <- boundary_constants
    if (name == "one_step") {
      inputs$T <- 1L; inputs$y <- inputs$y[1L]; inputs$X <- inputs$X[1L, , drop = FALSE]
      inputs$retros <- lapply(inputs$retros, function(x) x[1L])
    } else if (name == "missing_observations") {
      inputs$retros$nws[2L] <- NA_real_; inputs$retros$glofas[3L] <- NA_real_
      inputs$retros <- lapply(inputs$retros, function(x) { x[4L] <- NA_real_; x })
    } else {
      cst$stabilization$cov_eig_floor <- .05; cst$stabilization$cov_eig_cap <- 20
      cst$stabilization$cov_diag_jitter <- .001
    }
    reg <- e$ndlm_exact_build_registry(inputs, cst)
    args <- list(inputs = inputs, registry = reg, tau_by_source = c(usgs = 2, nws = 3, glofas = 5), constants = cst)
    set.seed(cfg$seed); before <- .Random.seed
    full <- do.call(e$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = TRUE))); after_full <- .Random.seed
    reduced <- do.call(e$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = FALSE)))
    check <- g1_compare(full, reduced, before, after_full, .Random.seed)
    record(paste0("g1.boundary_", name), if (check$pass) "pass" else "fail",
      "Exact direct-helper retention comparison; no stabilization, clipping or observation update is removed.", check)
  }
  unchanged <- identical(before_hashes, stats::setNames(vapply(files, agb_file_hash, character(1L)), names(before_hashes)))
  record("g1.source_unchanged", if (unchanged) "pass" else "fail", "Actual Gaussian source files remained unchanged.",
    list(source_sha256 = as.list(before_hashes), inherited_ndlm_environment_removed = as.list(inherited), threads = as.list(threads)))
  record("g1.warnings", if (length(warnings)) "inconclusive" else "pass", "Warnings must be classified before qualification.",
    list(count = length(warnings), messages = as.list(warnings)))
  ids <- vapply(rows, `[[`, character(1L), "id"); statuses <- vapply(rows, `[[`, character(1L), "status")
  ok <- !anyDuplicated(ids) && all(statuses %in% c("pass", "measured"))
  flush()
  if (!ok) stop("G1 component gates did not all pass.", call. = FALSE)
  invisible(list(required_case_ids = required, auxiliary_case_ids = auxiliary))
}

if (sys.nframe() == 0L) {
  status <- tryCatch(withCallingHandlers({ g1_main(); 0L }, warning = function(w) {
    # g1_main uses warn=2, so unexpected warnings remain visible and then fail
    # the component. The controller retains the complete child log.
    message("G1 warning: ", conditionMessage(w))
  }), error = function(e) { message("G1 component refused/failed: ", conditionMessage(e)); 1L })
  quit(save = "no", status = status)
}
