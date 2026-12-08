source(testthat::test_path("..", "..", "R/calibration/input_contract.R"))
source(testthat::test_path("..", "..", "R/calibration/gaussian_inputs.R"))
source(testthat::test_path("..", "..", "R/calibration/quantile_inputs.R"))
# Share the independent synthetic input fixture without executing another suite.
.fixture_assignment <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
  identical(x[[2L]], as.name("gaussian_input_fixture")), parse(testthat::test_path("test_calibration_gaussian_inputs.R")))
stopifnot(length(.fixture_assignment) == 1L)
eval(.fixture_assignment[[1L]])

quantile_input_expressions <- function(path) {
  assignment <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    identical(x[[2L]], as.name("objective_deltas")), parse(path))
  stopifnot(length(assignment) == 1L)
  e <- new.env(parent = baseenv()); eval(assignment[[1L]], e)
  as.list(body(e$objective_deltas))[-1L]
}

quantile_input_branch <- function(path) {
  candidates <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("if")) &&
    any(grepl("CALIBRATION_INPUT_SPEC", deparse(x[[2L]]), fixed = TRUE)) &&
    any(grepl("calibration_quantile_load_opt_in", deparse(x[[3L]]), fixed = TRUE)), quantile_input_expressions(path))
  stopifnot(length(candidates) == 1L)
  candidates[[1L]]
}

testthat::test_that("all six quantile input adapters preserve source order and actual issued weather", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_, UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL = "log1p_cms",
    UNIV_CUTOFF_DATE = NA_character_, DISC_W_CUTOFF_DATE = NA_character_,
    UNIV_FORECAST_START_DATE = NA_character_, DISC_W_FORECAST_START_DATE = NA_character_))
  for (family in c("AL", "exAL")) for (route in c("U-T1", "M-T0", "M-T1")) {
    result <- calibration_quantile_load_inputs(f$path, paste(family, route, sep = "-"),
      scale_contract = list(analysis_scale_fit_internal = "log1p_cms"))
    x <- result$legacy_frame
    testthat::expect_equal(dim(x$Y), c(if (route == "U-T1") 1L else 3L, 40L))
    testthat::expect_equal(unname(x$Y[1L, ]), log1p(f$history$usgs_cms))
    if (route != "U-T1") testthat::expect_equal(unname(x$Y[2L, ]), log1p(f$history$glofas_cms))
    testthat::expect_equal(x$ranges, c(28L, 8L))
    testthat::expect_equal(x$num_mem, c(51L, 7L))
    testthat::expect_equal(dim(x$ensembles[[1L]]), c(28L, 51L))
    testthat::expect_equal(dim(x$ensembles[[2L]]), c(8L, 7L))
    testthat::expect_equal(unname(x$X_f[1L, "PPT_antecedent3"]), 39)
    testthat::expect_false(result$production_fit_qualified)
    testthat::expect_false(result$calibration$source_contract$verification_read)
    testthat::expect_equal(max(x$San_Lorenzo_Daily_USGS_R$Date), as.Date(f$spec$origin))
  }
  incomplete <- f$spec; incomplete$policy$release$products <- NULL
  jsonlite::write_json(incomplete, f$path, auto_unbox = TRUE)
  for (family in c("AL", "exAL")) for (route in c("U-T1", "M-T0", "M-T1"))
    testthat::expect_error(calibration_quantile_load_inputs(f$path, paste(family, route, sep = "-")), "nwm_release_pending")
})

testthat::test_that("actual monolith opt-in input branches skip unused files and live retrieval", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  root <- normalizePath(testthat::test_path("..", ".."))
  withr::local_envvar(c(CALIBRATION_CODE_ROOT = root, CALIBRATION_INPUT_SPEC = f$path,
    CALIBRATION_INPUT_SPEC_SHA256 = calibration_input_sha256(f$path), UNIFIED_CUTOFF_DATE = f$spec$origin,
    UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL = "log1p_cms", UNIV_CUTOFF_DATE = NA_character_,
    DISC_W_CUTOFF_DATE = NA_character_, UNIV_FORECAST_START_DATE = NA_character_, DISC_W_FORECAST_START_DATE = NA_character_))
  scripts <- c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
  for (file in scripts) for (al in c(TRUE, FALSE)) {
    e <- new.env(parent = globalenv())
    e$UNIV_AL_MODE <- e$DISC_W_AL_MODE <- al
    e$UNIV_LEGACY_SCALE_CONTRACT <- list(analysis_scale_fit_internal = "log1p_cms")
    e$read.csv <- e$disc_w_read_covariates <- e$readNWISdv <- function(...) stop("Unused legacy reader called", call. = FALSE)
    eval(quantile_input_branch(file.path(root, file)), e)
    testthat::expect_equal(e$TT, 40L)
    testthat::expect_equal(nrow(e$X_f), 28L)
    testthat::expect_false(exists("principal_components_df", e, inherits = FALSE))
    testthat::expect_false(exists("ELI_lon", e, inherits = FALSE))
    testthat::expect_false(e$.calibration_quantile_inputs$production_fit_qualified)
  }
  # The unset opt-in retains the old branch and its first reader.
  Sys.unsetenv("CALIBRATION_INPUT_SPEC")
  for (file in scripts) {
    e <- new.env(parent = globalenv())
    e$UNIV_COVARIATES_DIR <- ""
    e$read.csv <- e$resolve_covariate_path <- e$disc_w_read_covariates <- function(...) stop("Original input branch", call. = FALSE)
    e$disc_w_paths <- list(cov_1_eli_path = "missing", cov_2_oni_path = "missing")
    testthat::expect_error(eval(quantile_input_branch(file.path(root, file)), e), "Original input branch")
  }
})

testthat::test_that("all seven probabilities retain actual base and source-segment construction", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_, UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL = "log1p_cms"))
  e <- new.env(parent = globalenv())
  e$polytrendMod <- getExportedValue("exdqlm", "polytrendMod")
  e$seasMod <- getExportedValue("exdqlm", "seasMod")
  e$bdiag <- Matrix::bdiag
  sys.source(testthat::test_path("..", "..", "R/unified/families/exdqlm_multivar_structure.R"), e)
  for (file in c("DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")) {
    expressions <- quantile_input_expressions(testthat::test_path("..", "..", file))
    loops <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("for")) &&
      any(grepl("GG_list[[j]]", deparse(x), fixed = TRUE)) && any(grepl("GG_tsc", deparse(x), fixed = TRUE)), expressions)
    testthat::expect_length(loops, 1L)
    keep <- grepl("transfer_forecast", file, fixed = TRUE)
    loaded <- calibration_quantile_load_inputs(f$path, if (keep) "exAL-M-T1" else "exAL-M-T0")$legacy_frame
    for (tau in c(.05, .2, .35, .5, .65, .8, .95)) {
      model <- e$exdqlm_multivar_build_structure(mean(loaded$Y) + stats::sd(loaded$Y) * stats::qnorm(tau),
        .5 * stats::sd(loaded$Y), .999, .999, .999, .999, 1, 1)
      testthat::expect_equal(model$p, 7L)
      e$p <- model$p; e$J <- 2L; e$px <- ncol(loaded$X); e$ppx <- e$px + 1L
      e$lambda <- .97; e$X_f <- loaded$X_f; e$ranges <- loaded$ranges
      e$result_GG <- e$exdqlm_multivar_create_block_diag(model$model$GG, 3L)
      e$result_FF <- e$exdqlm_multivar_create_block_diag(model$model$FF, 3L)
      e$result_FF[1:7, ] <- matrix(model$model$FF, 7, 3)
      e$FF_list <- e$GG_list <- vector("list", 2)
      if (keep) {
        e$r_vec_local <- c(8L, 20L); e$seg_start_local <- c(1L, 9L)
      }
      eval(loops[[1L]], e)
      testthat::expect_equal(vapply(e$FF_list, nrow, integer(1)), if (keep) c(25L, 18L) else c(21L, 14L))
      if (keep) {
        testthat::expect_equal(dim(e$GG_list[[1L]]), c(25L, 25L, 8L))
        testthat::expect_equal(dim(e$GG_list[[2L]]), c(18L, 18L, 20L))
        testthat::expect_equal(unname(e$GG_list[[2L]][15, 16:18, 1]), as.numeric(loaded$X_f[9, ]))
      }
    }
  }
})

testthat::test_that("scale decisions and original structured-factor restrictions are not bypassed", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_, UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL = "log1p_cms"))
  testthat::expect_error(calibration_quantile_load_inputs(f$path, "exAL-U-T1",
    scale_contract = list(analysis_scale_fit_internal = "log_log1p_cms")), "explicit log1p")
  root <- normalizePath(testthat::test_path("..", ".."))
  for (file in c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")) {
    expressions <- quantile_input_expressions(file.path(root, file))
    guards <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("if")) &&
      any(grepl("qph_guard(TT_sub", deparse(x), fixed = TRUE)), expressions)
    testthat::expect_length(guards, 1L)
  }
  e <- new.env(parent = globalenv())
  guard_functions <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    is.symbol(x[[2L]]) && as.character(x[[2L]]) %in% c("qph_enabled", "qph_guard"),
    parse(file.path(root, "R/model_audit/quantile_driver_hooks.R")))
  invisible(lapply(guard_functions, eval, envir = e))
  withr::local_envvar(c(QUANTILE_SCALE_FACTOR_MODE = "structured_ig", QUANTILE_FACTOR_SCOPE = "",
    QUANTILE_SYNTHETIC_MANIFEST = ""))
  testthat::expect_error(e$qph_guard(10250L, "U"), "requires an explicit synthetic fixture")
})

testthat::test_that("actual univariate state construction accepts the strict features at all seven probabilities", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_, UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL = "log1p_cms",
    QUANTILE_SCALE_FACTOR_MODE = "legacy", DIRECT_REGRESSION_ENABLED = "false"))
  expressions <- quantile_input_expressions(testthat::test_path("..", "..", "OptimalModelSLexAL.r"))
  assigned <- function(x, key) is.call(x) && as.character(x[[1L]])[1L] %in% c("<-", "=") &&
    is.symbol(x[[2L]]) && identical(as.character(x[[2L]]), key)
  start <- which(vapply(expressions, assigned, logical(1), key = "s_yy"))
  finish <- which(vapply(expressions, assigned, logical(1), key = "L"))
  finish <- finish[finish > start][1L]
  testthat::expect_length(start, 1L)
  e <- new.env(parent = globalenv())
  # This extracted state-construction block uses the direct-settings helper
  # imported near the start of the actual driver. Make that dependency local
  # rather than relying on a preceding test to populate the global environment.
  sys.source(testthat::test_path("..", "..", "R/unified/covariate_state_spec.R"), envir = e)
  e$polytrendMod <- getExportedValue("exdqlm", "polytrendMod")
  e$seasMod <- getExportedValue("exdqlm", "seasMod"); e$bdiag <- Matrix::bdiag
  for (key in c("make_df_mat", "make_df_mat_k")) {
    fn <- Filter(function(x) assigned(x, key), expressions[seq_len(start - 1L)])
    stopifnot(length(fn) >= 1L); eval(fn[[length(fn)]], e)
  }
  loaded <- calibration_quantile_load_inputs(f$path, "exAL-U-T1")$legacy_frame
  list2env(loaded, e)
  e$harmonics <- c(1, 2, 1/6.8068493)
  e$df_t <- e$df_s1 <- e$df_s2 <- e$df_s67 <- .999
  e$df_trans <- .99999999; e$df_covs <- .99999
  e$lam1 <- e$lam2 <- 1; e$lambda <- .97; e$use_covariates <- TRUE
  for (tau in c(.05, .2, .35, .5, .65, .8, .95)) {
    e$p0 <- tau
    for (i in seq.int(start, finish - 1L)) eval(expressions[[i]], e)
    testthat::expect_equal(e$p, 7L)
    testthat::expect_equal(dim(e$FF), c(11L, 1L, 40L))
    testthat::expect_equal(dim(e$GG), c(11L, 11L, 40L))
    testthat::expect_equal(unname(e$GG[8, 9:11, 2]), as.numeric(loaded$X[2, ]))
  }
})
