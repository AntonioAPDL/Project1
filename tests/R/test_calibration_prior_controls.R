# Bounded prior-constructor tests: no model fitting, native compilation or data.
prior_repo <- normalizePath(testthat::test_path("..", ".."))
source(file.path(prior_repo, "R", "calibration", "prior_controls.R"))
prior_keys <- c("NDLM_A_SIGMA", "NDLM_B_SIGMA", "NDLM_UNIV_N0", "NDLM_UNIV_S0",
  "DISC_GAMSIG_PRIOR_SIGMA_MEAN", "DISC_GAMSIG_PRIOR_SIGMA_VARIANCE",
  "DISC_GAMSIG_PRIOR_GAMMA_LOCATION", "DISC_GAMSIG_PRIOR_GAMMA_SCALE", "DISC_GAMSIG_PRIOR_GAMMA_DF")

prior_objective_expressions <- function(path) {
  expression <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    identical(x[[2L]], as.name("objective_deltas")), parse(path))
  stopifnot(length(expression) == 1L)
  as.list(expression[[1L]][[3L]][[3L]])[-1L]
}

prior_constructor_case <- function(file, al = FALSE, opt_in = TRUE) {
  file <- file.path(prior_repo, file)
  code <- prior_objective_expressions(file)
  loops <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("for")) &&
    xor("PriorSigma" %in% all.names(x), "PriorGamma" %in% all.names(x)), code)
  # Only the actual default prior loops: unrelated forecast/source loops are excluded.
  loops <- Filter(function(x) "is.na" %in% all.names(x) && !"update_gamma_sigma" %in% all.names(x), loops)
  stopifnot(length(loops) == 2L)
  branches <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("if")) &&
    "calibration_quantile_prior_apply" %in% all.names(x), code)
  stopifnot(length(branches) == 1L)
  e <- new.env(parent = baseenv())
  e$J <- if (grepl("OptimalModelSLexAL", file, fixed = TRUE)) 0L else 2L
  e$JJJ <- e$J + 1L
  e$PriorSigma <- array(NA_real_, c(e$JJJ, 2L)); e$PriorGamma <- array(NA_real_, c(e$JJJ, 3L))
  e$UNIV_AL_MODE <- e$DISC_W_AL_MODE <- al
  if (grepl("transfer_forecast", file, fixed = TRUE)) {
    top <- parse(file)
    wanted <- c("disc_env_pos_num", "disc_env_num", prior_keys[5:9])
    assignments <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
      is.symbol(x[[2L]]) && as.character(x[[2L]]) %in% wanted, as.list(top))
    stopifnot(length(assignments) == 7L)
    invisible(lapply(assignments, eval, envir = e))
  }
  invisible(lapply(loops, eval, envir = e))
  before <- list(PriorSigma = e$PriorSigma, PriorGamma = e$PriorGamma)
  if (!opt_in) e$sys.source <- function(...) stop("Unset opt-in unexpectedly read a helper")
  eval(branches[[1L]], e)
  list(before = before, after = list(PriorSigma = e$PriorSigma, PriorGamma = e$PriorGamma),
       record = if (exists(".calibration_prior_controls", e, inherits = FALSE)) e$.calibration_prior_controls else NULL)
}

testthat::test_that("all six actual quantile prior constructors preserve their default parameters", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  withr::local_envvar(c(CALIBRATION_INPUT_SPEC = "explicit_synthetic_prior_fixture", CALIBRATION_CODE_ROOT = prior_repo))
  files <- c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
  for (file in files) for (al in c(TRUE, FALSE)) {
    result <- prior_constructor_case(file, al)
    testthat::expect_identical(result$after, result$before)
    testthat::expect_identical(result$record$effective, result$after)
    testthat::expect_identical(result$record$gamma_prior_active, !al)
    testthat::expect_false(result$record$initialization_changed)
    testthat::expect_false(result$record$skewness_support_changed)
  }
})

testthat::test_that("shared sigma controls reach actual U and M arrays with the correct moments", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  withr::local_envvar(c(CALIBRATION_INPUT_SPEC = "explicit_synthetic_prior_fixture", CALIBRATION_CODE_ROOT = prior_repo,
    DISC_GAMSIG_PRIOR_SIGMA_MEAN = "2", DISC_GAMSIG_PRIOR_SIGMA_VARIANCE = "4"))
  for (file in c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r"))
    for (al in c(TRUE, FALSE)) {
      result <- prior_constructor_case(file, al)
      shape <- result$after$PriorSigma[, 1L]; scale <- result$after$PriorSigma[, 2L]
      testthat::expect_equal(unname(shape), rep(3, length(shape)))
      testthat::expect_equal(unname(scale), rep(4, length(scale)))
      # Independent inverse-gamma mean and variance formulas.
      testthat::expect_equal(scale / (shape - 1), rep(2, length(shape)))
      testthat::expect_equal(scale^2 / ((shape - 1)^2 * (shape - 2)), rep(4, length(shape)))
      testthat::expect_match(result$record$units$sigma, "not Gaussian observation variance")
    }
})

testthat::test_that("gamma controls are truncated-t scale parameters and do not alter support", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  withr::local_envvar(c(CALIBRATION_INPUT_SPEC = "explicit_synthetic_prior_fixture", CALIBRATION_CODE_ROOT = prior_repo,
    DISC_GAMSIG_PRIOR_GAMMA_LOCATION = "-0.25", DISC_GAMSIG_PRIOR_GAMMA_SCALE = "1.5", DISC_GAMSIG_PRIOR_GAMMA_DF = "5"))
  for (file in c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")) {
    result <- prior_constructor_case(file)
    testthat::expect_equal(unname(result$after$PriorGamma[1L, ]), c(-.25, 1.5, 5))
    testthat::expect_match(result$record$units$gamma_prior, "scale \\(not variance\\)")
    testthat::expect_error(prior_constructor_case(file, al = TRUE), "inactive")
  }
})

testthat::test_that("unset opt-in never reads the helper and retains old constructor behavior", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  withr::local_envvar(c(CALIBRATION_INPUT_SPEC = NA_character_, CALIBRATION_CODE_ROOT = "missing",
    DISC_GAMSIG_PRIOR_SIGMA_MEAN = "2", DISC_GAMSIG_PRIOR_SIGMA_VARIANCE = "4"))
  for (file in c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")) {
    result <- prior_constructor_case(file, opt_in = FALSE)
    testthat::expect_identical(result$before, result$after)
    testthat::expect_null(result$record)
  }
})

testthat::test_that("invalid explicit requests and ineffective extreme moments fail before fitting", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  empty_sigma <- matrix(NA_real_, 3L, 2L); empty_gamma <- matrix(NA_real_, 3L, 3L)
  for (entry in list(c("DISC_GAMSIG_PRIOR_SIGMA_MEAN", "-1"), c("DISC_GAMSIG_PRIOR_SIGMA_VARIANCE", "0"),
    c("DISC_GAMSIG_PRIOR_GAMMA_LOCATION", "Inf"), c("DISC_GAMSIG_PRIOR_GAMMA_SCALE", "NA"),
    c("DISC_GAMSIG_PRIOR_GAMMA_DF", "0"))) {
    withr::with_envvar(stats::setNames(entry[2L], entry[1L]),
      testthat::expect_error(calibration_quantile_prior_apply(empty_sigma, empty_gamma, "exAL-M-T0"), "Invalid explicit"))
  }
  withr::with_envvar(c(DISC_GAMSIG_PRIOR_SIGMA_MEAN = "1e-150", DISC_GAMSIG_PRIOR_SIGMA_VARIANCE = "1e300"),
    testthat::expect_error(calibration_quantile_prior_apply(empty_sigma, empty_gamma, "exAL-U-T1"), "cannot be represented"))
  testthat::expect_error(calibration_quantile_prior_apply(matrix(1, 3L, 2L), matrix(1, 3L, 3L),
    "exAL-M-T1", validate_only = TRUE), "Requested/effective prior mismatch")
})

testthat::test_that("Gaussian constructors preserve old defaults and expose only opt-in M shape/rate", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  withr::local_envvar(c(CALIBRATION_INPUT_SPEC = NA_character_, CALIBRATION_CODE_ROOT = prior_repo))
  for (family in c("ndlm_main", "ndlm_univar")) {
    path <- file.path("R/unified/families", family, "00_constants.R")
    baseline <- new.env(parent = baseenv()); current <- new.env(parent = baseenv())
    original <- system2("git", c("show", paste0("b18b445:", path)), stdout = TRUE)
    eval(parse(text = original), baseline); sys.source(file.path(prior_repo, path), current)
    key <- if (family == "ndlm_main") "ndlm_theory_constants" else "ndlm_univar_theory_constants"
    testthat::expect_identical(current[[key]](), baseline[[key]]())
    withr::with_envvar(c(NDLM_A_SIGMA = "3", NDLM_B_SIGMA = "4"),
      testthat::expect_identical(current[[key]](), baseline[[key]]()))
    withr::with_envvar(c(CALIBRATION_INPUT_SPEC = "explicit_synthetic_prior_fixture"), {
      result <- current[[key]]()
      record <- attr(result, "calibration_prior_controls")
      testthat::expect_true(is.list(record) && !record$method_changed)
      if (family == "ndlm_main") {
        overridden <- withr::with_envvar(c(NDLM_A_SIGMA = "3", NDLM_B_SIGMA = "4"), current[[key]]())
        testthat::expect_equal(overridden$a_sigma, 3)
        testthat::expect_equal(overridden$b_sigma, 4)
        testthat::expect_match(record$units$random_variable, "observation variance")
        withr::with_envvar(c(NDLM_A_SIGMA = "0"), testthat::expect_error(current[[key]](), "Invalid explicit"))
      } else {
        testthat::expect_equal(result$n0, 20)
        testthat::expect_equal(result$S0, 1)
        withr::with_envvar(c(NDLM_UNIV_N0 = "1e-12"),
          testthat::expect_error(current[[key]](), "Requested/effective prior mismatch"))
      }
    })
  }
})

testthat::test_that("the actual Gaussian variance coordinate consumes the selected shape and rate", {
  withr::local_envvar(stats::setNames(rep(NA_character_, length(prior_keys)), prior_keys))
  withr::local_envvar(c(NDLM_A_SIGMA = "3", NDLM_B_SIGMA = "4"))
  controls <- calibration_gaussian_prior_apply(list(a_sigma = 2, b_sigma = 2), "N-M-T1")
  definition <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    identical(x[[2L]], as.name("ndlm_exact_sigma_update")),
    parse(file.path(prior_repo, "R/unified/families/ndlm_main/08_vb_cavi_exact.R")))
  testthat::expect_length(definition, 1L)
  owner <- new.env(parent = baseenv()); eval(definition[[1L]], owner)
  sequence <- list(y = list(2), H = list(matrix(1, 1L, 1L)), sources = list("usgs"))
  smoother <- list(smooth_mean = list(1), smooth_cov = list(matrix(.25, 1L, 1L)))
  answer <- owner$ndlm_exact_sigma_update(sequence, smoother, c("usgs", "nws", "glofas"), controls)
  # Single frozen analytic coordinate, not a model fit: E[(y-theta)^2] = 1+.25.
  testthat::expect_equal(unname(answer$shape), c(3.5, 3, 3))
  testthat::expect_equal(unname(answer$rate), c(4.625, 4, 4))
  testthat::expect_equal(unname(answer$counts), c(1L, 0L, 0L))
})

cat("Bounded prior constructor checks completed; no fits or numerical method changes.\n")
