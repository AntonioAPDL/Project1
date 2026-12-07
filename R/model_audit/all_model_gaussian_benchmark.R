# Guarded, source-owned Gaussian benchmark adapter. This file defines functions;
# sourcing it performs no fit or compilation. No numerical formula is replaced.
#
# CLI: SCIENTIFIC_ROOT OUT FIXTURE U|drop|keep capture|profile|timing r|cpp
#      SWEEPS [REPEATS]
# SWEEPS is 2..4 for a capped multivariate workload; U always performs its one
# closed-form pass. REPEATS is 1..7 and defaults to one. A timing repeat executes
# the same actual route afresh, with identical RNG initialization and fresh output.

agb_version <- function() "gaussian_actual_route_benchmark_v1"
agb_hash <- function(x) digest::digest(x, algo = "sha256", serialize = TRUE, serializeVersion = 2L)
agb_file_hash <- function(x) digest::digest(file = x, algo = "sha256")

agb_required_case_ids <- function(repeats) {
  c("gaussian.guard", "gaussian.call_path", unlist(lapply(seq_len(repeats), function(rep)
    paste0(c("gaussian.route.repeat_", "gaussian.save_reload.repeat_", "gaussian.rng_capture.repeat_"), rep))),
    "gaussian.native_ownership", "gaussian.source_unchanged", "gaussian.warnings")
}

agb_evidence_document <- function(rows, warnings, spec) {
  list(schema_version = 1L, kind = "bounded_gaussian_driver_benchmark", rows = rows,
    metadata = list(adapter = agb_version(), warnings = as.list(warnings), full_data = FALSE,
      model = spec$model, mode = spec$mode, backend = spec$backend,
      required_case_ids = as.list(agb_required_case_ids(spec$repeats))))
}

agb_parse_args <- function(args) {
  if (!length(args) %in% c(7L, 8L)) stop(paste(
    "Usage: run_all_model_gaussian_benchmark.R SCIENTIFIC_ROOT OUT FIXTURE",
    "U|drop|keep capture|profile|timing r|cpp SWEEPS [REPEATS]"), call. = FALSE)
  integer_arg <- function(x, lo, hi, label) {
    n <- suppressWarnings(as.numeric(x))
    if (length(n) != 1L || !is.finite(n) || n != as.integer(n) || n < lo || n > hi)
      stop(label, " must be an integer in ", lo, "..", hi, ".", call. = FALSE)
    as.integer(n)
  }
  if (!args[4L] %in% c("U", "drop", "keep") ||
      !args[5L] %in% c("capture", "profile", "timing") || !args[6L] %in% c("r", "cpp"))
    stop("Unsupported route, mode or backend.", call. = FALSE)
  reps <- integer_arg(if (length(args) == 8L) args[8L] else "1", 1L, 7L, "REPEATS")
  if (args[5L] != "timing" && reps != 1L) stop("Capture/profile modes require one repeat.", call. = FALSE)
  list(root = normalizePath(args[1L], mustWork = TRUE),
    out = normalizePath(args[2L], mustWork = FALSE),
    fixture = normalizePath(args[3L], mustWork = TRUE), route = args[4L], mode = args[5L],
    backend = args[6L], sweeps = integer_arg(args[7L], 2L, 4L, "SWEEPS"),
    repeats = reps, seed = 20261206L, draws = 64L,
    model = c(U = "N-U-T1", drop = "N-M-T0", keep = "N-M-T1")[[args[4L]]])
}

agb_environment <- function(spec, origin, iteration_out) {
  path <- function(name) file.path(spec$fixture, name)
  harmonic_string <- paste(format(c(1, 2, 1 / 6.8068493), digits = 17, scientific = FALSE, trim = TRUE), collapse = ",")
  common <- c(NDLM_SHARED_INPUT_ROOT = "", NDLM_RETROS_CSV = path("retros.csv"),
    NDLM_NWS_FORECAST_CSV = path("nws.csv"), NDLM_GLOFAS_FORECAST_CSV = path("glofas.csv"),
    NDLM_PARAMETERS_TXT = path("parameters.txt"),
    NDLM_COV1_ELI_CSV = path("eli.csv"), NDLM_COV2_ONI_CSV = path("oni.csv"),
    NDLM_PPT_CSV = path("ppt.csv"), NDLM_SOIL_CSV = path("soil.csv"), NDLM_PCA_CSV = path("pca.csv"),
    UNIFIED_COVARIATE_FEATURES_CSV = path("features.csv"), UNIFIED_CUTOFF_DATE = origin,
    UNIFIED_LEGACY_FIT_INPUT_SCALE = "log1p_cms", UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL = "log1p_cms",
    UNIFIED_TRANSFORM_POLICY = "log1p_only", DISC_USE_PREV = "FALSE", UNIV_USE_PREV = "FALSE")
  m <- c(NDLM_KALMAN_BACKEND = spec$backend, NDLM_FORECAST_TRANSFER_MODE = if (spec$route == "U") "keep" else spec$route,
    NDLM_GAMSIG_MAX_ITER = as.character(spec$sweeps), NDLM_GAMSIG_MIN_TOTAL_ITERS = as.character(spec$sweeps),
    NDLM_GAMSIG_CONVERGENCE_TOL = "1e-6", NDLM_GAMSIG_ELBO_TOL = "1e-6", NDLM_GAMSIG_ELBO_REL_TOL = "2.5e-4",
    NDLM_POSTERIOR_DRAWS = as.character(spec$draws), NDLM_FORECAST_HORIZON_CAP = "28",
    NDLM_DF_T = "0.9999", NDLM_DF_S1 = "0.9999", NDLM_DF_S2 = "0.9999", NDLM_DF_S67 = "0.9999",
    NDLM_DF_DISCREP = "0.9999", NDLM_DF_TRANS = "0.9999", NDLM_DF_COVS = "0.9999", NDLM_LAMBDA = "0.99",
    NDLM_SEASONAL_PERIOD = "363.5854", NDLM_SEASONAL_HARMONICS = harmonic_string,
    NDLM_COV_EIG_FLOOR = "1e-8", NDLM_COV_EIG_CAP = "1e8", NDLM_COV_DIAG_JITTER = "1e-10",
    NDLM_SIGMA_UPPER_CAP = "1e12", NDLM_SIGMA_UPDATE_DAMPING = "1", NDLM_LATENT_VAR_CAP_MULT = "1e4",
    NDLM_LATENT_VAR_CAP_ABS = "1e8", NDLM_FORECAST_IW_C_FACTOR = "1", NDLM_FORECAST_IW_EPSILON0 = "48",
    NDLM_FORECAST_IW_DOF_OFFSET = "4", NDLM_FORECAST_IW_SCALE_MULT = "1", NDLM_FORECAST_IW_JITTER = "1e-8",
    NDLM_OUT_DIR = iteration_out, NDLM_THEORY_SUMMARY_LOG = file.path(iteration_out, "summary.log"),
    NDLM_THEORY_PROGRESS_LOG = file.path(iteration_out, "progress.log"),
    UNIFIED_NDLM_RDATA_OUT = file.path(iteration_out, "fit.RData"))
  u <- c(NDLM_UNIV_KALMAN_BACKEND = spec$backend, NDLM_UNIV_FORECAST_TRANSFER_MODE = "keep",
    NDLM_UNIV_FORECAST_HORIZON_CAP = "28", NDLM_UNIV_POSTERIOR_DRAWS = as.character(spec$draws),
    NDLM_UNIV_DF_T = "0.9999", NDLM_UNIV_DF_S1 = "0.9999", NDLM_UNIV_DF_S2 = "0.9999", NDLM_UNIV_DF_S67 = "0.9999",
    NDLM_UNIV_DF_TRANS = "0.9999", NDLM_UNIV_DF_COVS = "0.9999", NDLM_UNIV_LAMBDA = "0.99",
    NDLM_UNIV_SEASONAL_PERIOD = "363.5854", NDLM_UNIV_SEASONAL_HARMONICS = harmonic_string,
    NDLM_UNIV_N0 = "20", NDLM_UNIV_S0 = "1", NDLM_UNIV_COV_EIG_FLOOR = "1e-8",
    NDLM_UNIV_COV_EIG_CAP = "1e8", NDLM_UNIV_COV_DIAG_JITTER = "1e-10",
    NDLM_UNIV_OUT_DIR = iteration_out, NDLM_UNIV_THEORY_SUMMARY_LOG = file.path(iteration_out, "summary.log"),
    UNIFIED_NDLM_UNIVAR_RDATA_OUT = file.path(iteration_out, "fit.RData"))
  c(common, m, u)
}

agb_module_paths <- function(root, route) {
  family <- if (route == "U") "ndlm_univar" else "ndlm_main"
  modules <- if (route == "U") c("00_constants.R", "01_inputs.R", "02_model_spec.R",
    "03_filter_forecast_fit.R", "04_save_state.R", "05_fitloop.R", "zz_run.R") else
    c("00_constants.R", "01_inputs.R", "02_model_spec.R", "03_vb_updates.R", "07_state_registry.R",
      "08_vb_cavi_exact.R", "04_elbo.R", "05_fitloop.R", "06_save_state.R", "zz_run.R")
  c(file.path(root, "R", "unified", "families", "shared_input_helpers.R"),
    file.path(root, "R", "unified", "families", family, modules))
}

agb_replace_cpp_call <- function(expr) {
  count <- 0L
  walk <- function(x) {
    if (!is.call(x)) return(x)
    if (identical(x[[1L]], quote(Rcpp::sourceCpp))) {
      count <<- count + 1L
      x[[1L]] <- as.name(".agb_source_cpp")
      return(x)
    }
    for (i in seq_along(x)) if (is.call(x[[i]])) x[[i]] <- walk(x[[i]])
    x
  }
  out <- walk(expr)
  if (count != 1L) stop("Expected exactly one sourceCpp call in the active Gaussian loader.", call. = FALSE)
  list(body = out, substitutions = count)
}

agb_scientific_payload <- function(fit, constants, inputs, constructor, rng) {
  # Paths, logs and timing are separate provenance. Everything else in the fit
  # is scientific/diagnostic content and must survive a mode comparison.
  fit$progress_log_path <- NULL
  inputs$input_paths <- NULL
  list(schema_version = 1L, fit = fit, constants = constants, inputs = inputs,
    constructor = constructor, rng = rng)
}

agb_build_identity <- function(native) {
  package_version <- function(name) if (requireNamespace(name, quietly = TRUE)) as.character(utils::packageVersion(name)) else NA_character_
  config_keys <- c("CXX", "CXXFLAGS", "CXX11", "CXX11FLAGS", "CXX14", "CXX14FLAGS", "CXX14STD", "CXX17", "CXX17FLAGS", "SHLIB_CXX14LD", "SHLIB_CXX14LDFLAGS")
  configs <- stats::setNames(lapply(config_keys, function(key) {
    value <- suppressWarnings(system2(file.path(R.home("bin"), "R"), c("CMD", "config", key), stdout = TRUE, stderr = TRUE))
    list(value = value, exit_status = if (is.null(attr(value, "status"))) 0L else attr(value, "status"))
  }), config_keys)
  compiler <- strsplit(trimws(paste(configs$CXX14$value, collapse = " ")), "[[:space:]]+")[[1L]][1L]
  compiler_path <- unname(Sys.which(compiler))
  compiler_version <- if (nzchar(compiler_path)) suppressWarnings(system2(compiler_path, "--version", stdout = TRUE, stderr = TRUE)) else character()
  makevars <- unique(c(Sys.getenv(c("R_MAKEVARS_USER", "R_MAKEVARS_SITE")),
    file.path(path.expand("~"), ".R", "Makevars")))
  makevars <- makevars[nzchar(makevars) & file.exists(makevars)]
  list(source = agb_file_hash(native), R = R.version.string, platform = R.version$platform,
    Rcpp = package_version("Rcpp"), RcppArmadillo = package_version("RcppArmadillo"),
    RcppEigen = package_version("RcppEigen"), BH = package_version("BH"),
    header_dependencies = lapply(c("Rcpp", "RcppArmadillo", "RcppEigen", "BH"), function(pkg) {
      include <- system.file("include", package = pkg)
      if (!nzchar(include)) return(list(package = pkg, available = FALSE))
      paths <- sort(list.files(include, recursive = TRUE, full.names = TRUE, all.files = TRUE))
      paths <- paths[!dir.exists(paths)]
      content <- stats::setNames(vapply(paths, agb_file_hash, character(1L)), substring(paths, nchar(include) + 2L))
      list(package = pkg, available = TRUE, files = length(paths), content_sha256 = agb_hash(content))
    }),
    compiler_configuration = configs, compiler_path = compiler_path, compiler_version = compiler_version,
    makevars_sha256 = as.list(stats::setNames(vapply(makevars, agb_file_hash, character(1L)), makevars)),
    external_libraries = as.list(extSoftVersion()),
    flags = as.list(Sys.getenv(c("PKG_CXXFLAGS", "PKG_LIBS", "CXX", "CXX14", "CXX17", "MAKEFLAGS", "R_MAKEVARS_USER", "R_MAKEVARS_SITE"))))
}

agb_run <- function(spec, bootstrap_root) {
  for (pkg in c("digest", "jsonlite")) if (!requireNamespace(pkg, quietly = TRUE))
    stop("Gaussian benchmark requires ", pkg, ".", call. = FALSE)
  threads <- Sys.getenv(c("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
  if (any(threads != "1")) stop("Launch the benchmark with all declared numerical thread controls set to one.", call. = FALSE)
  guard_path <- file.path(bootstrap_root, "R", "model_audit", "all_model_optimization_guards.R")
  if (!file.exists(guard_path)) stop("Common all-model fixture guard is required.", call. = FALSE)
  guard_env <- new.env(parent = baseenv()); guard_env$setNames <- stats::setNames
  sys.source(guard_path, guard_env)
  manifest_path <- file.path(spec$fixture, "fixture_manifest.json")
  manifest <- jsonlite::read_json(manifest_path, simplifyVector = TRUE)
  if (!identical(as.integer(manifest$history_rows), 48L) ||
      !identical(manifest$scale, "log1p_cms")) stop("This adapter qualifies only the original 48-row fixture.", call. = FALSE)
  consumed <- stats::setNames(file.path(spec$fixture, c("retros.csv", "nws.csv", "glofas.csv", "features.csv")),
    c("retros.csv", "nws.csv", "glofas.csv", "features.csv"))
  retros <- utils::read.csv(consumed[["retros.csv"]], stringsAsFactors = FALSE, check.names = FALSE)
  if (!"Date" %in% names(retros)) stop("Fixture retros requires Date.", call. = FALSE)
  dates <- as.Date(retros$Date)
  protected <- unique(c(spec$root, bootstrap_root,
    file.path(dirname(dirname(spec$root)), "project1_ucsc_phd")))
  extra <- Sys.getenv("ALL_MODEL_PROTECTED_ROOTS_JSON", "")
  if (nzchar(extra)) protected <- unique(c(protected, unlist(jsonlite::read_json(extra))))
  guard <- guard_env$amo_guard_inputs(manifest_path, consumed, 48L, min(dates), as.Date(manifest$origin),
    spec$out, spec$model, repo_root = spec$root, protected_roots = protected,
    warm_start = FALSE, offline = TRUE, scope = "synthetic")
  dir.create(spec$out, recursive = TRUE, showWarnings = FALSE)
  spec$out <- normalizePath(spec$out, mustWork = TRUE)
  rows <- list(); warns <- character()
  write_json <- function(value, name) jsonlite::write_json(value, file.path(spec$out, name),
    pretty = TRUE, auto_unbox = TRUE, null = "null", na = "null", digits = 16)
  record <- function(id, status, detail, metrics = list()) {
    row <- list(id = id, status = status, scope = spec$model, detail = detail)
    if (length(metrics)) {
      if (is.null(names(metrics)) || any(!nzchar(names(metrics)))) stop("Evidence metrics must be named.", call. = FALSE)
      row$metrics <- metrics
    }
    rows[[length(rows) + 1L]] <<- row
    write_json(agb_evidence_document(rows, warns, spec), "evidence.json")
  }
  record("gaussian.guard", "pass", "Common verified synthetic input/output guard passed before output creation.",
    list(fixture_sha256 = agb_file_hash(manifest_path), model = spec$model))
  execution_complete <- FALSE
  on.exit(if (!execution_complete) try(record("gaussian.execution", "fail",
    paste("Execution did not complete:", geterrmessage())), silent = TRUE), add = TRUE)
  scientific <- agb_module_paths(spec$root, spec$route)
  runner <- file.path(spec$root, "scripts", if (spec$route == "U") "run_ndlm_univar.R" else "run_ndlm_main.R")
  native <- file.path(spec$root, "R", "unified", "families", if (spec$route == "U") "ndlm_univar" else "ndlm_main",
    if (spec$route == "U") "ndlm_univar_kalman_backend.cpp" else "ndlm_kalman_backend.cpp")
  pinned <- unique(c(scientific, runner, native))
  if (any(!file.exists(pinned))) stop("The selected scientific checkout is incomplete.", call. = FALSE)
  source_sha <- stats::setNames(vapply(pinned, agb_file_hash, character(1L)), substring(pinned, nchar(spec$root) + 2L))
  inherited <- Sys.getenv(); inherited <- inherited[grepl("^NDLM_", names(inherited))]
  if (length(inherited)) Sys.unsetenv(names(inherited))
  # Fresh workers may reuse their own loaded version on timing repetitions, but
  # may never inherit a same-named native routine from another source tree.
  exports <- if (spec$route == "U") c("ndlm_univar_filter_forward_cpp", "ndlm_univar_forecast_h_cpp",
    "ndlm_univar_backward_smoother_cpp") else c("ndlm_kalman_smoother_cpp", "ndlm_kalman_smoother_tv_cpp")
  if (any(vapply(exports, exists, logical(1L), mode = "function", envir = .GlobalEnv, inherits = TRUE)))
    stop("A fresh R worker with no preloaded Gaussian native exports is required.", call. = FALSE)
  previous_wd <- getwd(); on.exit(setwd(previous_wd), add = TRUE); setwd(spec$root)
  env <- new.env(parent = globalenv())
  source_started <- proc.time()
  for (path in scientific) sys.source(path, env)
  source_seconds <- unname((proc.time() - source_started)[["elapsed"]])
  # Confirm dispatch by inspecting the loaded function, not by reconstructing
  # either the iterative or closed-form fitting algorithm in this adapter.
  dispatch <- if (spec$route == "U") env$ndlm_univar_fit else env$ndlm_theory_fit
  target <- if (spec$route == "U") "ndlm_univar_run_closed_form" else "ndlm_exact_fit"
  if (!target %in% all.names(body(dispatch))) stop("Active Gaussian dispatch changed.", call. = FALSE)
  loader_name <- if (spec$route == "U") "ndlm_univar_kalman_load_cpp" else "ndlm_theory_kalman_load_cpp"
  adapted <- agb_replace_cpp_call(body(env[[loader_name]]))
  body(env[[loader_name]]) <- adapted$body
  builds <- list(); owned_cache <- NULL
  build_key <- agb_build_identity(native)
  if (spec$backend == "cpp" && (is.na(build_key$Rcpp) || is.na(build_key$RcppArmadillo)))
    stop("The explicitly selected CPP backend requires Rcpp and RcppArmadillo.", call. = FALSE)
  cache <- file.path(dirname(spec$out), "native_cache", paste0(basename(native), "_", agb_hash(build_key)))
  cache_path <- guard_env$amo_resolve_path(cache, must_exist = FALSE)
  if (any(vapply(guard$protected_roots, function(root) guard_env$amo_inside(cache_path, root), logical(1L))))
    stop("Native cache would be inside a protected root.", call. = FALSE)
  env$.agb_source_cpp <- function(file, ...) {
    if (spec$backend != "cpp" || !identical(normalizePath(file), normalizePath(native)))
      stop("Native loading is permitted only for the explicitly selected pinned backend.", call. = FALSE)
    if (!identical(agb_file_hash(native), build_key$source)) stop("Pinned native source changed.", call. = FALSE)
    dir.create(cache, recursive = TRUE, showWarnings = FALSE)
    t0 <- proc.time()
    Rcpp::sourceCpp(native, env = env, cacheDir = cache, rebuild = FALSE)
    dlls <- getLoadedDLLs()
    paths <- vapply(dlls, function(x) x[["path"]], character(1L))
    owned <- paths[startsWith(paths, paste0(normalizePath(cache), .Platform$file.sep))]
    if (!length(owned)) stop("Compiled Gaussian DLL is outside its version-owned cache.", call. = FALSE)
    owned_cache <<- owned
    builds[[length(builds) + 1L]] <<- list(source = native, source_sha256 = build_key$source,
      cache = cache, loaded_dlls = as.list(owned), loaded_dll_sha256 = as.list(vapply(owned, agb_file_hash, character(1L))),
      elapsed_seconds = unname((proc.time() - t0)[["elapsed"]]))
    invisible(TRUE)
  }
  record("gaussian.call_path", "pass", "Actual family source order and active fit dispatch are pinned; only native source/cache ownership is adapted.",
    list(entrypoint = runner, target = target, source_seconds = source_seconds, source_sha256 = as.list(source_sha),
      native_loader_substitutions = adapted$substitutions))
  timings <- list(); current <- NULL; rep_index <- 0L; measurement_active <- FALSE
  arg <- function(values, name, position) if (name %in% names(values)) values[[name]] else values[[position]]
  instrument <- function(name, stage, capture = NULL) {
    force(name); force(stage); force(capture)
    if (!exists(name, env, inherits = FALSE)) stop("Missing expected benchmark function: ", name, call. = FALSE)
    original <- env[[name]]
    env[[name]] <- local({
      fn <- original; function(...) {
        if (!measurement_active) return(fn(...))
        before <- proc.time(); completed <- FALSE
        on.exit({
          dt <- proc.time() - before
          timings[[length(timings) + 1L]] <<- list(repeat_index = rep_index, stage = stage, function_name = name,
            elapsed_seconds = unname(dt[["elapsed"]]), user_seconds = unname(dt[["user.self"]]),
            system_seconds = unname(dt[["sys.self"]]), completed = completed,
            scope = "inclusive; nested stages must not be summed")
        }, add = TRUE)
        value <- fn(...); completed <- TRUE
        if (!is.null(capture)) capture(value, list(...))
        value
      }
    })
  }
  input_name <- if (spec$route == "U") "ndlm_univar_load_inputs" else "ndlm_theory_load_inputs"
  fit_name <- if (spec$route == "U") "ndlm_univar_fit" else "ndlm_theory_fit"
  pack_name <- if (spec$route == "U") "ndlm_univar_pack_compat_outputs" else "ndlm_theory_pack_compat_outputs"
  constructor_name <- if (spec$route == "U") "ndlm_univar_build_model_sequences" else "ndlm_exact_build_registry"
  instrument(input_name, "input_load_transform", function(value, args) current$inputs <- value)
  instrument(constructor_name, "model_constructor", function(value, args) current$constructor <- value)
  instrument(fit_name, "fit_total", function(value, args) {
    current$fit <- value; current$constants <- arg(args, "constants", 2L)
  })
  instrument(pack_name, "compatibility_pack")
  if (spec$route == "U") {
    stages <- c(ndlm_univar_filter_forward = "history_filter", ndlm_univar_backward_smoother = "history_smoother",
      ndlm_univar_forecast_h = "forecast", ndlm_univar_cov_stabilize_array = "export_covariance_hardening",
      ndlm_univar_draw_state_t = "historical_draws", ndlm_univar_draw_segment_t = "forecast_state_draws",
      ndlm_univar_loglik_sequence = "objective_trace")
    for (name in names(stages)) instrument(name, stages[[name]])
  } else {
    stages <- c(ndlm_exact_hist_forward_pass = "adaptive_history_filter", ndlm_exact_forecast_prior_anchor = "fixed_prior_anchor",
      ndlm_exact_build_unified_sequence = "sequence_construction", ndlm_exact_state_sequence_smoother = "state_filter_smoother",
      ndlm_exact_sigma_update = "sigma_residual_update", ndlm_exact_sigma_damp = "sigma_damping",
      ndlm_exact_forecast_scatter = "forecast_scatter", ndlm_exact_collect_state_summaries = "final_state_summaries",
      ndlm_theory_state_draws = "historical_draws")
    for (name in names(stages)) instrument(name, stages[[name]])
    instrument("ndlm_exact_objective_proxy", "objective", function(value, args) {
      if (spec$mode != "timing") current$trajectory[[length(current$trajectory) + 1L]] <- list(
        objective = value, sequence = arg(args, "sequence", 1L), smoother = arg(args, "smoother", 2L),
        sigma_shape = arg(args, "sigma_shape", 4L), sigma_rate = arg(args, "sigma_rate", 5L),
        w_factors = arg(args, "w_factors", 6L))
    })
  }
  results <- list(); effective <- NULL
  for (rep in seq_len(spec$repeats)) {
    rep_index <- rep; current <- new.env(parent = emptyenv()); current$trajectory <- list()
    iteration_out <- file.path(spec$out, sprintf("repeat_%02d", rep))
    if (file.exists(iteration_out) || dir.exists(iteration_out)) stop("A repeat output already exists.", call. = FALSE)
    dir.create(iteration_out, recursive = TRUE)
    effective <- agb_environment(spec, manifest$origin, iteration_out)
    do.call(Sys.setenv, as.list(effective))
    # Paths are explicit even though loaders have fallback branches. Verify
    # those exact values immediately before the actual production wrapper.
    actual_consumed <- c("retros.csv" = Sys.getenv("NDLM_RETROS_CSV"), "nws.csv" = Sys.getenv("NDLM_NWS_FORECAST_CSV"),
      "glofas.csv" = Sys.getenv("NDLM_GLOFAS_FORECAST_CSV"), "features.csv" = Sys.getenv("UNIFIED_COVARIATE_FEATURES_CSV"))
    if (!identical(actual_consumed, consumed)) stop("Actual Gaussian input paths differ from the guarded fixture.", call. = FALSE)
    RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(spec$seed)
    rng_before <- list(kind = RNGkind(), state = .Random.seed)
    profile_path <- file.path(iteration_out, "Rprof.out")
    if (spec$mode == "profile") Rprof(profile_path, interval = 0.01,
      memory.profiling = isTRUE(capabilities("profmem")))
    run_start <- proc.time()
    measurement_active <- TRUE
    result <- tryCatch(withCallingHandlers({
      runner_fn <- env[[if (spec$route == "U") "unified_run_ndlm_univar_theory" else "unified_run_ndlm_main_theory"]]
      runner_fn(spec$seed, file.path(iteration_out, "fit.RData"), file.path(iteration_out, "summary.log"))
    }, warning = function(w) {
      warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning")
    }), finally = {
      measurement_active <- FALSE
      if (spec$mode == "profile") Rprof(NULL)
    })
    run_time <- proc.time() - run_start
    rng_after <- list(kind = RNGkind(), state = .Random.seed)
    if (spec$mode == "profile") {
      ps <- summaryRprof(profile_path, memory = if (isTRUE(capabilities("profmem"))) "both" else "none")
      saveRDS(ps, file.path(iteration_out, "Rprof_summary.rds"))
    }
    fit <- current$fit; inputs <- current$inputs; constructor <- current$constructor
    stopifnot(is.list(fit), is.list(inputs), is.list(constructor), identical(as.integer(fit$T), 48L),
      identical(current$constants$kalman_backend, spec$backend), fit$iterations_completed == if (spec$route == "U") 1L else spec$sweeps,
      ncol(fit$samp_sigma) == spec$draws, all(is.finite(fit$new_theta$sm)), all(is.finite(fit$new_theta$sC)),
      all(is.finite(fit$new_theta$exps)), all(is.finite(fit$new_theta$exps2)),
      identical(fit$new_theta$internal_scale, "log1p_cms"),
      identical(as.integer(unname(fit$K_vec)), c(as.integer(manifest$forecast_horizons[2L]), as.integer(manifest$forecast_horizons[1L]))))
    if (spec$route != "U") stopifnot(isTRUE(fit$state_factor_consistency$final_state_refreshed),
      identical(fit$forecast_transfer_mode, spec$route))
    saved <- new.env(parent = emptyenv()); load(file.path(iteration_out, "fit.RData"), saved)
    packed <- env[[pack_name]](fit)
    stopifnot(identical(sort(ls(saved)), sort(ls(packed))))
    for (key in ls(saved)) if (!identical(get(key, saved), get(key, packed)))
      stop("Actual save/reload changed packed content: ", key, call. = FALSE)
    payload <- agb_scientific_payload(fit, current$constants, inputs, constructor,
      list(before = rng_before, after = rng_after))
    saveRDS(payload, file.path(iteration_out, "scientific_payload.rds"), version = 2L)
    if (spec$mode != "timing") saveRDS(current$trajectory, file.path(iteration_out, "sweep_trajectory.rds"), version = 2L)
    work <- list(history_rows = 48L, requested_sweeps = spec$sweeps,
      actual_iterations = fit$iterations_completed, draws = spec$draws,
      forecast_horizons = as.list(fit$K_vec), history_state_dimension = nrow(fit$new_theta$sm),
      state_dimension_by_lead = fit$state_dim_by_lead, stabilization = fit$stabilization,
      component_call_counts = as.list(table(vapply(Filter(function(x) x$repeat_index == rep,
        timings), function(x) x$function_name, character(1L)))))
    if (spec$route != "U") work$source_observation_counts <- as.list(fit$sigma_counts)
    results[[rep]] <- list(repeat_index = rep, driver_elapsed_seconds = unname(run_time[["elapsed"]]),
      driver_user_seconds = unname(run_time[["user.self"]]), driver_system_seconds = unname(run_time[["sys.self"]]),
      scientific_payload_sha256 = agb_file_hash(file.path(iteration_out, "scientific_payload.rds")),
      scientific_content_hash = agb_hash(payload), output_sha256 = agb_file_hash(file.path(iteration_out, "fit.RData")), work = work)
    record(paste0("gaussian.route.repeat_", rep), "pass", "Actual synthetic Gaussian loader/constructor/fit/pack/save route completed; capped sweeps are not convergence evidence.", work)
    record(paste0("gaussian.save_reload.repeat_", rep), "pass", "Actual production RData reload equals the complete compatibility pack.")
    record(paste0("gaussian.rng_capture.repeat_", rep), "pass", "Captured exact before/after R RNG states; cross-mode neutrality requires paired comparison.",
      list(before = agb_hash(rng_before), after = agb_hash(rng_after)))
    rm(fit, inputs, constructor, payload, saved, packed); current <- NULL
  }
  if (!identical(source_sha, stats::setNames(vapply(pinned, agb_file_hash, character(1L)), names(source_sha))))
    stop("Scientific source bytes changed while the benchmark was running.", call. = FALSE)
  if (!identical(vapply(consumed, agb_file_hash, character(1L)), unlist(guard$consumed_sha256)))
    stop("Consumed fixture bytes changed while the benchmark was running.", call. = FALSE)
  if (spec$backend == "cpp" && (!length(builds) || is.null(owned_cache))) stop("CPP backend did not load its pinned native source.", call. = FALSE)
  if (spec$backend == "r" && length(builds)) stop("R-only workload unexpectedly compiled a native backend.", call. = FALSE)
  record("gaussian.native_ownership", "pass", "Backend choice and version-owned compilation are explicit.",
    list(backend = spec$backend, compilations = length(builds), builds = builds))
  record("gaussian.source_unchanged", "pass", "Scientific source and consumed fixture hashes agree before and after execution.")
  record("gaussian.warnings", if (length(warns)) "inconclusive" else "pass",
    if (length(warns)) "Warnings were retained and require classification." else "No model or adapter warnings were observed.",
    list(count = length(warns), warnings = as.list(warns)))
  write_json(list(schema_version = 1L, adapter = agb_version(), spec = spec, guard = guard,
    source_sha256 = as.list(source_sha), bootstrap_sha256 = list(
      helper = agb_file_hash(file.path(bootstrap_root, "R", "model_audit", "all_model_gaussian_benchmark.R")),
      guard = agb_file_hash(guard_path), script = agb_file_hash(file.path(bootstrap_root, "scripts", "run_all_model_gaussian_benchmark.R"))),
    inherited_ndlm_environment_removed = as.list(inherited), effective_environment = as.list(effective),
    numerical_threads = as.list(threads),
    build_identity = build_key, results = results, scope = "48-row deterministic synthetic preparation only",
    numerical_qualification = "Actual route execution and local content checks; baseline/candidate equivalence and independent references are separate gates."), "receipt.json")
  write_json(list(rows = timings, source_seconds = source_seconds, builds = builds,
    repeats = results, interpretation = "Component rows are inclusive. Driver time includes actual save/logging and first requested compilation; forensic RDS writes and reload checks occur afterward."), "timings.json")
  execution_complete <- TRUE
  invisible(results)
}
