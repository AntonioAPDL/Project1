source(testthat::test_path("..", "..", "R", "environmetrics", "02_helpers_core.R"))
source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_univar", "00_constants.R"))
source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_univar", "02_model_spec.R"))
source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_univar", "03_filter_forecast_fit.R"))
source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_univar", "04_save_state.R"))

prediction_scalar_object <- function(v = 0.04) {
  list(internal_scale = "log1p_cms", sm_ens = list(matrix(0, 1L, 1L)),
       sC_ens = list(array(v, c(1L, 1L, 1L))),
       forecast_gauge_loading = list(1),
       forecast_horizon = list(K_max = 1L, K_overlap = 1L))
}

test_that("latent and observation innovations are independent and preserve the caller RNG", {
  n <- 100000L
  obj <- prediction_scalar_object(0.04)
  set.seed(92L)
  initial_rng <- .Random.seed
  out <- post_ndlm_fitted_predictive_draws(obj, rep(0.09, n), seed = 777L)
  expect_identical(.Random.seed, initial_rng)
  latent <- out$mean_loglog1p[, 1L]
  noise <- out$predictive_loglog1p[, 1L] - latent
  # Bounds exceed six approximate Monte Carlo standard errors.
  expect_lt(abs(cor(latent, noise)), 6 / sqrt(n))
  expect_lt(abs(var(latent) - 0.04), 6 * 0.04 * sqrt(2 / (n - 1)))
  expect_lt(abs(var(noise) - 0.09), 6 * 0.09 * sqrt(2 / (n - 1)))
  expect_lt(abs(var(out$predictive_loglog1p[, 1L]) - 0.13), 6 * 0.13 * sqrt(2 / (n - 1)))
  expect_false(identical(out$observation_noise_seed, 777L))
  expect_identical(out$predictive_loglog1p,
    post_ndlm_fitted_predictive_draws(obj, rep(0.09, n), seed = 777L)$predictive_loglog1p)
})

test_that("full gauge projection includes transfer and cross-covariance at changing dimensions", {
  n <- 100000L
  C <- matrix(c(0.04, 0.015, 0.015, 0.09), 2L)
  obj <- list(
    internal_scale = "log1p_cms",
    sm_ens = list(matrix(c(0.2, 0.3, 0.4, -0.1), 2L), matrix(0.7, 1L)),
    sC_ens = list(array(rep(C, 2L), c(2L, 2L, 2L)), array(0.02, c(1L, 1L, 1L))),
    forecast_gauge_loading = list(c(1, 1), c(1, -1), 2),
    forecast_horizon = list(K_max = 3L, K_overlap = 2L)
  )
  out <- post_ndlm_fitted_predictive_draws(obj, rep(0, n), p_state = 1L, seed = 310L)
  expect_identical(out$gauge_projection, "full_state")
  expect_equal(colMeans(out$predictive_loglog1p), c(0.5, 0.5, 1.4), tolerance = 0.008)
  expected <- c(drop(crossprod(c(1, 1), C %*% c(1, 1))),
                drop(crossprod(c(1, -1), C %*% c(1, -1))), 4 * 0.02)
  expect_equal(apply(out$predictive_loglog1p, 2L, var), expected, tolerance = 0.003)
  bad <- obj; bad$forecast_gauge_loading[[2L]] <- 1
  expect_error(post_ndlm_fitted_predictive_draws(bad, rep(0, 5)), "LOADING")
})

test_that("named gauge variance is used irrespective of source-row order", {
  n <- 60000L
  sigma <- rbind(nws = rep(0.8, n), usgs = rep(0.01, n), glofas = rep(1.2, n))
  out <- post_ndlm_fitted_predictive_draws(prediction_scalar_object(0), sigma, seed = 812L)
  expect_identical(out$sigma_source_used, "matrix_row_usgs")
  expect_equal(out$sigma_sd, rep(0.1, n))
  expect_lt(abs(var(out$predictive_loglog1p[, 1L]) - 0.01), 0.0005)
})

test_that("Student-t predictions retain their analytic CDF including heavy tails", {
  n <- 100000L
  spec <- list(family = "student_t", internal_scale = "log1p_cms", df = 3, location = c(0.1, 0.3), scale2 = c(0.01, 0.04))
  set.seed(97L); before <- .Random.seed
  out <- post_ndlm_fitted_predictive_draws(list(predictive_distribution = spec),
    n_samp = n, family = "univariate", seed = 999L)
  expect_identical(.Random.seed, before)
  probs <- c(0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)
  for (h in 1:2) {
    z <- (out$predictive_loglog1p[, h] - spec$location[h]) / sqrt(spec$scale2[h])
    empirical <- vapply(probs, function(p) mean(z <= qt(p, df = 3)), numeric(1))
    expect_true(all(abs(empirical - probs) < 6 * sqrt(probs * (1 - probs) / n)))
  }
  expect_identical(out$predictive_method, "integrated_student_t")
  expect_equal(out$predictive_log1p, out$predictive_loglog1p)
  expect_error(post_ndlm_fitted_predictive_draws(
    list(predictive_distribution = modifyList(spec, list(df = 0))),
    n_samp = 10L, family = "univariate"), "T_SPEC")
})

test_that("direct univariate draws are scored exactly without adding observation noise twice", {
  set.seed(814L)
  direct <- matrix(0.2 + 0.05 * rt(200L, df = 5), ncol = 2L)
  spec <- list(family = "student_t", internal_scale = "log1p_cms", df = 5, location = c(0.2, 0.2), scale2 = rep(0.05^2, 2))
  obj <- list(predictive_draws_loglog1p = direct, predictive_distribution = spec)
  out <- post_ndlm_fitted_predictive_draws(obj, matrix(1e6, 1, 100), family = "univariate")
  expect_identical(out$predictive_loglog1p, direct)
  expect_equal(out$predictive_log1p, direct)
  old <- post_ndlm_fitted_predictive_draws(list(internal_scale = "log1p_cms"), direct_predictive_draws = direct, family = "univariate")
  expect_identical(old$predictive_loglog1p, direct)
  expect_identical(old$predictive_method, "integrated_student_t")
})

test_that("historical Gaussian reconstruction is explicitly identified", {
  obj <- prediction_scalar_object(); obj$forecast_gauge_loading <- NULL
  out <- suppressWarnings(post_ndlm_fitted_predictive_draws(obj, rep(0.02, 20),
    FF_list = list(matrix(1)), family = "univariate"))
  expect_identical(out$predictive_method, "legacy_gaussian_independent_scale_mixture")
  expect_identical(out$gauge_projection, "legacy_base_state")
})

test_that("closed-form fit and both saved aliases preserve its predictive target", {
  Tn <- 18L; H <- 3L
  inputs <- list(y = 0.2 + 0.03 * sin(seq_len(Tn)), X_hist = matrix(0.1, Tn, 1L),
    X_future = matrix(0.1, H, 1L), T = Tn,
    forecast = list(K_max = H, K_overlap = 2L, K_vec = c(nws = H, glofas = 2L),
      nws = c(0.21, 0.24, 0.25), glofas = c(0.2, 0.22), K_cap = H, nws_len = H, glofas_len = 2L))
  constants <- ndlm_univar_theory_constants(345L)
  constants$kalman_backend <- "r"; constants$n_draws <- 200L; constants$S0 <- 0.001
  fit <- ndlm_univar_run_closed_form(inputs, constants)
  expect_identical(fit$new_theta$predictive_draws_loglog1p, fit$y_fore_draws)
  expect_equal(fit$new_theta$predictive_distribution$df, fit$n_T)
  expect_identical(fit$new_theta$forecast_covariance_type, "student_t_scale")
  expect_true(all(vapply(fit$new_theta$forecast_gauge_loading, length, integer(1)) == fit$p_total))
  env <- ndlm_univar_pack_compat_outputs(fit)
  for (suffix in c("50_NDLM_univar_synth_DISC", "50_NDLM_synth_DISC")) {
    theta <- get(paste0("new.theta.out_", suffix), env)
    pred <- post_ndlm_fitted_predictive_draws(theta, family = "univariate")
    expect_identical(pred$predictive_loglog1p, get(paste0("y.fore.draws_", suffix), env))
  }
})

# Execute the actual scoring expression from each large plotting module without
# its unrelated figures or real-data dependencies.
prediction_find_assignment <- function(expr, target) {
  if (missing(expr)) return(NULL)
  if (!is.recursive(expr)) return(NULL)
  if (is.call(expr) && identical(expr[[1L]], as.name("<-")) &&
      identical(expr[[2L]], as.name(target))) return(expr)
  for (child in as.list(expr)) {
    found <- prediction_find_assignment(child, target)
    if (!is.null(found)) return(found)
  }
  NULL
}

test_that("full and smoke scoring execute the saved Student-t target", {
  direct <- matrix(seq(-0.1, 0.2, length.out = 20), 10L, 2L)
  for (f in c("40_figures.R", "40_figures_smoke_fast.R")) {
    parsed <- parse(testthat::test_path("..", "..", "R", "environmetrics", f))
    scoring <- prediction_find_assignment(parsed, "ndlm_univar_sample_mat")
    expect_false(is.null(scoring))
    env <- new.env(parent = environment())
    env$ndlm_univar_env <- new.env(parent = emptyenv())
    env$ndlm_univar_obj_name <- "new.theta.out_50_NDLM_univar_synth_DISC"
    env$ndlm_univar_sigma_name <- "samp.sigma_50_NDLM_univar_synth_DISC"
    assign(env$ndlm_univar_obj_name, list(internal_scale = "log1p_cms"), env$ndlm_univar_env)
    assign(env$ndlm_univar_sigma_name, matrix(100, 1L, 10L), env$ndlm_univar_env)
    assign("y.fore.draws_50_NDLM_univar_synth_DISC", direct, env$ndlm_univar_env)
    eval(scoring, env)
    expect_equal(env$ndlm_univar_sample_mat, direct)
  }
})

test_that("NDLM-only module executes the identical integrated predictive draws", {
  direct <- matrix(seq(-0.1, 0.2, length.out = 20), 10L, 2L)
  env <- new.env(parent = environment())
  env$MODEL_RUN_NDLM_MAIN <- FALSE; env$MODEL_RUN_NDLM_UNIVAR <- TRUE
  env$MODEL_RUN_EXDQLM_MULTIVAR <- FALSE; env$MODEL_RUN_EXDQLM_UNIVAR <- FALSE
  env$FORECAST_START_DATE <- "2022-05-12"; env$CUTOFF_DATE <- "2022-05-11"
  env$profile_section <- function(label, expr) force(expr)
  env$new.theta.out_50_NDLM_synth_DISC <- list(internal_scale = "log1p_cms")
  env$samp.sigma_50_NDLM_synth_DISC <- matrix(100, 1L, 10L)
  env$y.fore.draws_50_NDLM_univar_synth_DISC <- direct
  parsed <- parse(testthat::test_path("..", "..", "R", "environmetrics", "40_figures_ndlm_only.R"))
  for (expr in parsed) {
    eval(expr, env)
    if (is.call(expr) && identical(expr[[1L]], as.name("<-")) &&
        identical(expr[[2L]], as.name("ndlm_mean_mat_loglog1p"))) break
  }
  expect_identical(env$ndlm_sample_mat_loglog1p, direct)
  expect_equal(env$ndlm_sample_mat_log1p, direct)
  expect_identical(env$ndlm_predictive_draws$predictive_method, "integrated_student_t")
})


test_that("Student-t state draws use the specified non-diagonal scale matrix", {
  scale <- matrix(c(0.04, 0.035, 0.035, 0.09), 2L)
  mu <- matrix(c(0.1, -0.2), 2L, 1L)
  n <- 80000L; df <- 8
  for (sampler in list(ndlm_univar_draw_state_t, ndlm_univar_draw_segment_t)) {
    draws <- sampler(mu, array(scale, c(2L, 2L, 1L)), df = df, n_draws = n, seed = 1304L)
    mat <- t(matrix(draws[, 1L, ], 2L, n))
    expect_equal(colMeans(mat), as.numeric(mu), tolerance = 0.006)
    expect_equal(cov(mat), scale * df / (df - 2), tolerance = 0.003)
    a <- c(1, -0.8)
    standardized <- drop((mat %*% a - as.numeric(crossprod(a, mu))) / sqrt(as.numeric(crossprod(a, scale %*% a))))
    p <- c(0.01, 0.05, 0.5, 0.95, 0.99)
    empirical <- vapply(p, function(q) mean(standardized <= qt(q, df)), numeric(1))
    expect_true(all(abs(empirical - p) < 6 * sqrt(p * (1 - p) / n)))
  }
})

test_that("Gaussian export retains full loadings and approximation diagnostics", {
  env <- new.env(parent = environment())
  sys.source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_main", "04_elbo.R"), env)
  sys.source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_main", "06_save_state.R"), env)
  fit <- list(new_theta = list(), state_registry = list(lead_specs = list(list(h_usgs = c(1, 0, 1)))),
    objective_type = "partial_objective_proxy", state_factor_consistency = list(residual = 0.02),
    variational_factors = list(sigma_shape = 4, sigma_rate = 2), seq_elbo = c(1, 2))
  packed <- env$ndlm_theory_pack_compat_outputs(fit)
  theta <- get("new.theta.out_50_NDLM_synth_DISC", packed)
  state <- get("ndlm_main_theory_state", packed)
  expect_identical(theta$forecast_gauge_loading, list(c(1, 0, 1)))
  expect_identical(theta$forecast_covariance_type, "gaussian_covariance")
  expect_identical(theta$internal_scale, "log1p_cms")
  expect_identical(state$objective_type, fit$objective_type)
  expect_identical(state$state_factor_consistency, fit$state_factor_consistency)
  expect_identical(state$variational_factors, fit$variational_factors)
})


test_that("current Gaussian scoring preserves log1p units and historical units are explicit", {
  loc <- log1p(12)
  n <- 100L
  current <- list(internal_scale = "log1p_cms", forecast_mean_draws_loglog1p = matrix(loc, n, 1L))
  out <- post_ndlm_fitted_predictive_draws(current, rep(0, n))
  expect_equal(out$predictive_log1p, matrix(loc, n, 1L))
  expect_equal(expm1(out$predictive_log1p), matrix(12, n, 1L))
  expect_identical(out$internal_scale_source, "explicit")
  legacy <- current; legacy$internal_scale <- NULL
  old <- suppressWarnings(post_ndlm_fitted_predictive_draws(legacy, rep(0, n)))
  expect_equal(old$predictive_log1p, exp(matrix(loc, n, 1L)))
  expect_identical(old$internal_scale_source, "legacy_default")
})

test_that("full and smoke multivariate scoring honor the fitted observation units", {
  loc <- log1p(12)
  for (f in c("40_figures.R", "40_figures_smoke_fast.R")) {
    parsed <- parse(testthat::test_path("..", "..", "R", "environmetrics", f))
    scoring <- prediction_find_assignment(parsed, "ndlm_pred")
    expect_false(is.null(scoring))
    env <- new.env(parent = environment())
    env$new.theta.out_50_NDLM_synth_DISC <- list(internal_scale = "log1p_cms",
      forecast_mean_draws_loglog1p = matrix(loc, 20L, 1L))
    env$ndlm_sigma_draws <- rep(0, 20L)
    eval(scoring, env)
    expect_equal(env$ndlm_pred$predictive_log1p, matrix(loc, 20L, 1L))
    expect_identical(env$ndlm_pred$internal_scale, "log1p_cms")
  }
})


test_that("univariate builder observes all seasonal pairs in history and forecasts", {
  constants <- ndlm_univar_theory_constants(9L)
  # Distinct exactly separated frequencies make observability well-conditioned.
  constants$period <- 16; constants$harmonics <- c(1, 2, 3)
  inputs <- list(y = rep(1, 16), X_hist = matrix(0, 16, 1),
                 X_future = matrix(0, 4, 1), forecast = list(K_max = 4L))
  base_loading <- c(1, 1, 0, 1, 0, 1, 0)
  for (keep in c(TRUE, FALSE)) {
    constants$transfer_active_forecast_window <- keep
    model <- ndlm_univar_build_model_sequences(inputs, constants)
    expect_equal(model$F_hist, matrix(rep(c(base_loading, 1, 0), 16), 16, byrow = TRUE))
    expect_equal(model$F_future, matrix(rep(c(base_loading, as.numeric(keep), 0), 4), 4, byrow = TRUE))
    # Propagate pure initial cosine/sine coordinates through the actual builder.
    # References are the closed-form rotation response, independent of filtering.
    for (j in seq_len(3)) {
      omega <- 2 * pi * constants$harmonics[j] / constants$period
      for (phase in 0:1) {
        state <- numeric(9); state[2L + 2L * (j - 1L) + phase] <- 1
        observed <- numeric(4)
        for (h in seq_len(4)) {
          state <- drop(model$G_future[, , h] %*% state)
          observed[h] <- crossprod(model$F_future[h, ], state)
        }
        reference <- if (phase == 0) cos(omega * seq_len(4)) else sin(omega * seq_len(4))
        expect_equal(observed, reference, tolerance = 1e-12)
      }
    }
  }
  G <- model$G_hist[1:7, 1:7, 1]
  power <- diag(7); O <- matrix(0, 16, 7)
  for (k in seq_len(16)) { O[k, ] <- base_loading %*% power; power <- G %*% power }
  reference <- cbind(1, do.call(cbind, lapply(1:3, function(j) {
    angle <- (0:15) * 2 * pi * j / 16
    cbind(cos(angle), sin(angle))
  })))
  expect_equal(O, reference, tolerance = 1e-12, ignore_attr = TRUE)
  expect_equal(qr(O)$rank, 7L)
  expect_equal(eigen(crossprod(O), symmetric = TRUE)$values, c(16, rep(8, 6)), tolerance = 1e-10)
})
