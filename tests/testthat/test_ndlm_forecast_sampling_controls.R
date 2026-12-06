source(testthat::test_path("..", "..", "R", "environmetrics", "02_helpers_core.R"))

forecast_control_env <- function(draws = "", resample = "", seed = "", code) {
  keys <- c("UNIFIED_NDLM_FORECAST_DRAWS", "UNIFIED_NDLM_FORECAST_RESAMPLE", "UNIFIED_NDLM_FORECAST_SEED")
  old <- Sys.getenv(keys, unset = NA_character_)
  on.exit({
    Sys.unsetenv(keys)
    present <- !is.na(old)
    if (any(present)) do.call(Sys.setenv, as.list(old[present]))
  })
  do.call(Sys.setenv, as.list(setNames(c(draws, resample, seed), keys)))
  force(code)
}

forecast_control_gaussian <- function() {
  C <- matrix(c(0.04, 0.015, 0.015, 0.09), 2L)
  list(internal_scale = "log1p_cms", forecast_covariance_type = "gaussian_covariance",
    forecast_mean_draws_loglog1p = matrix(-999, 48L, 2L),
    sm_ens = list(matrix(c(0.2, 0.3, 0.4, -0.1), 2L)),
    sC_ens = list(array(rep(C, 2L), c(2L, 2L, 2L))),
    forecast_gauge_loading = list(c(1, 1), c(1, -1)),
    forecast_horizon = list(K_max = 2L, K_overlap = 2L),
    observation_variance = list(shape = c(nws = 20, usgs = 8), rate = c(nws = 100, usgs = 0.28)))
}

forecast_control_student <- function() list(
  predictive_distribution = list(family = "student_t", internal_scale = "log1p_cms",
    df = 5, location = c(0.2, 0.5), scale2 = c(0.04, 0.09)),
  predictive_draws_loglog1p = matrix(-999, 64L, 2L))

test_that("forecast count overrides small Gaussian and Student-t caches without expanding history", {
  forecast_control_env(code = {
    obj <- forecast_control_gaussian()
    obj$sm <- structure(list(), class = "historical_state_is_not_needed")
    out <- post_ndlm_fitted_predictive_draws(obj, rep(1e6, 48), n_samp = 4096L)
    expect_identical(dim(out$predictive_log1p), c(4096L, 2L))
    expect_true(out$forecast_draw_control$cache_overridden)
    expect_false(out$forecast_draw_control$cache_used)
    expect_identical(out$sigma_source_used, "saved_usgs_inverse_gamma_factor")
    expect_identical(out$gauge_projection, "full_state")
    expect_equal(obj$forecast_mean_draws_loglog1p, matrix(-999, 48L, 2L))
    expect_identical(out$sample_dependence, "marginal_per_lead")
    nu <- post_ndlm_fitted_predictive_draws(forecast_control_student(),
      n_samp = 4096L, family = "univariate")
    expect_identical(dim(nu$predictive_log1p), c(4096L, 2L))
    expect_true(nu$forecast_draw_control$cache_overridden)
    expect_false(nu$forecast_draw_control$cache_used)
    expect_identical(nu$predictive_method, "integrated_student_t")
  })
})

test_that("regenerated Gaussian predictions have the full projected covariance plus one IG error", {
  forecast_control_env(code = {
    n <- 100000L
    set.seed(22); before <- .Random.seed
    out <- post_ndlm_fitted_predictive_draws(forecast_control_gaussian(),
      rep(1e6, 48), n_samp = n, resample = TRUE, seed = 315L)
    expect_identical(.Random.seed, before)
    expect_equal(colMeans(out$mean_internal), c(0.5, 0.5), tolerance = 0.006)
    # h'C h includes both off-diagonal terms; E[V]=b/(a-1).
    state_var <- c(0.16, 0.10)
    variance_mean <- 0.28 / 7
    variance_second <- 0.28^2 / (7 * 6)
    noise <- out$predictive_internal - out$mean_internal
    expect_lt(abs(cor(out$mean_internal[, 1], noise[, 1])), 6 / sqrt(n))
    expect_lt(abs(mean(out$sigma_sd^2) - variance_mean), 0.001)
    for (h in 1:2) {
      target <- state_var[h] + variance_mean
      fourth <- 3 * state_var[h]^2 + 6 * state_var[h] * variance_mean + 3 * variance_second
      expect_lt(abs(var(out$predictive_internal[, h]) - target),
        6 * sqrt((fourth - target^2) / n))
      expect_lt(abs(var(out$mean_internal[, h]) - state_var[h]),
        6 * state_var[h] * sqrt(2 / n))
    }
    expect_identical(out$predictive_internal,
      post_ndlm_fitted_predictive_draws(forecast_control_gaussian(), rep(0, 48),
        n_samp = n, resample = TRUE, seed = 315L)$predictive_internal)
    expect_equal(out$predictive_log1p, out$predictive_internal)
  })
})

test_that("regenerated univariate predictions follow the integrated Student-t CDF", {
  forecast_control_env(code = {
    n <- 80000L
    out <- post_ndlm_fitted_predictive_draws(forecast_control_student(),
      n_samp = n, resample = TRUE, family = "univariate", seed = 419L)
    spec <- forecast_control_student()$predictive_distribution
    probs <- c(0.01, 0.05, 0.5, 0.95, 0.99)
    for (h in 1:2) {
      thresholds <- spec$location[h] + sqrt(spec$scale2[h]) * qt(probs, spec$df)
      empirical <- vapply(thresholds, function(x) mean(out$predictive_internal[, h] <= x), numeric(1))
      expect_true(all(abs(empirical - probs) < 6 * sqrt(probs * (1 - probs) / n)))
    }
    expect_null(out$sigma_sd)
  })
})

test_that("absent controls preserve caches and impossible regeneration fails explicitly", {
  forecast_control_env(code = {
    nu <- forecast_control_student()
    out <- post_ndlm_fitted_predictive_draws(nu, family = "univariate")
    expect_identical(out$predictive_internal, nu$predictive_draws_loglog1p)
    expect_true(out$forecast_draw_control$cache_used)
    bad <- forecast_control_gaussian(); bad$observation_variance <- NULL
    expect_error(post_ndlm_fitted_predictive_draws(bad, rep(0.1, 48), n_samp = 4096L), "VARIANCE_FACTOR")
    expect_error(post_ndlm_fitted_predictive_draws(list(internal_scale = "log1p_cms",
      predictive_draws_loglog1p = matrix(0, 64, 2)), n_samp = 4096L), "CACHE")
    expect_error(post_ndlm_fitted_predictive_draws(nu, n_samp = 4.5), "N_SAMP")
    expect_error(post_ndlm_fitted_predictive_draws(nu, resample = "TRUE"), "RESAMPLE")
  })
})

forecast_control_find_assignment <- function(expr, target) {
  if (missing(expr) || !is.recursive(expr)) return(NULL)
  if (is.call(expr) && identical(expr[[1L]], as.name("<-")) &&
      identical(expr[[2L]], as.name(target))) return(expr)
  for (child in as.list(expr)) {
    found <- forecast_control_find_assignment(child, target)
    if (!is.null(found)) return(found)
  }
  NULL
}

test_that("actual full and smoke scoring expressions honor forecast-only environment controls", {
  forecast_control_env("4096", "TRUE", "991", {
    for (filename in c("40_figures.R", "40_figures_smoke_fast.R")) {
      parsed <- parse(testthat::test_path("..", "..", "R", "environmetrics", filename))
      env <- new.env(parent = environment())
      env$new.theta.out_50_NDLM_synth_DISC <- forecast_control_gaussian()
      env$ndlm_sigma_draws <- rep(1e6, 48)
      eval(forecast_control_find_assignment(parsed, "ndlm_pred"), env)
      expect_false(inherits(env$ndlm_pred, "error"))
      expect_identical(dim(env$ndlm_pred$predictive_log1p), c(4096L, 2L))
      expect_identical(env$ndlm_pred$forecast_draw_control$seed, 991L)
      env$ndlm_univar_env <- new.env(parent = emptyenv())
      env$ndlm_univar_obj_name <- "new.theta.out_50_NDLM_univar_synth_DISC"
      env$ndlm_univar_sigma_name <- "samp.sigma_50_NDLM_univar_synth_DISC"
      assign(env$ndlm_univar_obj_name, forecast_control_student(), env$ndlm_univar_env)
      assign(env$ndlm_univar_sigma_name, matrix(1e6, 1, 64), env$ndlm_univar_env)
      eval(forecast_control_find_assignment(parsed, "ndlm_univar_sample_mat"), env)
      expect_identical(dim(env$ndlm_univar_sample_mat), c(4096L, 2L))
    }
  })
})

test_that("packed multivariate object retains the analytic observation variance factor", {
  env <- new.env(parent = environment())
  sys.source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_main", "04_elbo.R"), env)
  sys.source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_main", "06_save_state.R"), env)
  factors <- forecast_control_gaussian()$observation_variance
  fit <- list(new_theta = forecast_control_gaussian(),
    state_registry = list(lead_specs = list(list(h_usgs = c(1, 1)), list(h_usgs = c(1, -1)))),
    variational_factors = list(observation_variance = factors), seq_elbo = c(1, 2))
  packed <- env$ndlm_theory_pack_compat_outputs(fit)
  theta <- get("new.theta.out_50_NDLM_synth_DISC", packed)
  expect_identical(theta$observation_variance, factors)
  out <- forecast_control_env(code = post_ndlm_fitted_predictive_draws(theta,
    n_samp = 4096, resample = TRUE))
  expect_identical(dim(out$predictive_internal), c(4096L, 2L))
})

test_that("Gaussian-only post module honors the forecast count for both Gaussian families", {
  forecast_control_env("4096", "TRUE", "991", {
    parsed <- parse(testthat::test_path("..", "..", "R", "environmetrics", "40_figures_ndlm_only.R"))
    for (univariate in c(FALSE, TRUE)) {
      env <- new.env(parent = environment())
      env$MODEL_RUN_NDLM_MAIN <- !univariate; env$MODEL_RUN_NDLM_UNIVAR <- univariate
      env$MODEL_RUN_EXDQLM_MULTIVAR <- FALSE; env$MODEL_RUN_EXDQLM_UNIVAR <- FALSE
      env$FORECAST_START_DATE <- "2022-05-12"; env$CUTOFF_DATE <- "2022-05-11"
      env$profile_section <- function(label, expr) force(expr)
      env$new.theta.out_50_NDLM_synth_DISC <- if (univariate) forecast_control_student() else forecast_control_gaussian()
      env$samp.sigma_50_NDLM_synth_DISC <- matrix(1e6, 1L, if (univariate) 64L else 48L)
      for (expr in parsed) {
        eval(expr, env)
        if (is.call(expr) && identical(expr[[1L]], as.name("<-")) &&
            identical(expr[[2L]], as.name("ndlm_mean_mat_loglog1p"))) break
      }
      expect_identical(dim(env$ndlm_sample_mat_log1p), c(4096L, 2L))
      expect_identical(env$ndlm_predictive_draws$forecast_draw_control$seed, 991L)
      expect_false(env$ndlm_predictive_draws$forecast_draw_control$cache_used)
    }
  })
})

forecast_control_find_named <- function(expr, name) {
  if (missing(expr) || !is.recursive(expr)) return(NULL)
  if (is.call(expr) && name %in% names(expr)) return(expr[[name]])
  for (child in as.list(expr)) {
    found <- forecast_control_find_named(child, name)
    if (!is.null(found)) return(found)
  }
  NULL
}

test_that("stage configuration expressions separate fitted-state and forecast draw counts", {
  env <- new.env(parent = environment())
  env$cfg <- list(models = list(ndlm_main = list(posterior_draws = 48L),
    ndlm_univar = list(posterior_draws = 64L)),
    post = list(ndlm_forecast_draws = 4096L, ndlm_forecast_resample = TRUE, ndlm_forecast_seed = 991L))
  env$unified_get <- function(cfg, path, default) {
    out <- cfg
    for (key in path) out <- out[[key]]
    if (is.null(out)) default else out
  }
  fit <- parse(testthat::test_path("..", "..", "R", "unified", "stages", "stage_fit.R"))
  post <- parse(testthat::test_path("..", "..", "R", "unified", "stages", "stage_post.R"))
  expect_identical(eval(forecast_control_find_named(fit, "NDLM_POSTERIOR_DRAWS"), env), "48")
  expect_identical(eval(forecast_control_find_named(fit, "NDLM_UNIV_POSTERIOR_DRAWS"), env), "64")
  expect_identical(eval(forecast_control_find_named(post, "UNIFIED_NDLM_FORECAST_DRAWS"), env), "4096")
  expect_identical(eval(forecast_control_find_named(post, "UNIFIED_NDLM_FORECAST_RESAMPLE"), env), "TRUE")
  expect_identical(eval(forecast_control_find_named(post, "UNIFIED_NDLM_FORECAST_SEED"), env), "991")
  env$cfg <- list()
  expect_identical(eval(forecast_control_find_named(fit, "NDLM_POSTERIOR_DRAWS"), env), "48")
  expect_identical(eval(forecast_control_find_named(post, "UNIFIED_NDLM_FORECAST_DRAWS"), env), "")
  expect_identical(eval(forecast_control_find_named(post, "UNIFIED_NDLM_FORECAST_RESAMPLE"), env), "FALSE")
})
