# Small synthetic cases only: no campaign or reference inputs are loaded.
direct_gaussian_env <- new.env(parent = globalenv())
for (file in c("00_constants.R", "02_model_spec.R", "03_vb_updates.R", "07_state_registry.R", "08_vb_cavi_exact.R", "04_elbo.R", "06_save_state.R")) sys.source(testthat::test_path("..", "..", "R/unified/families/ndlm_main", file), direct_gaussian_env)
for (file in c("00_constants.R", "02_model_spec.R", "03_filter_forecast_fit.R", "04_save_state.R")) sys.source(testthat::test_path("..", "..", "R/unified/families/ndlm_univar", file), direct_gaussian_env)
sys.source(testthat::test_path("..", "..", "R/model_audit/gaussian_reference.R"), direct_gaussian_env)
direct_gaussian_inputs <- function() {
  x <- direct_gaussian_env$model_audit_gaussian_inputs()
  colnames(x$X) <- colnames(x$X_future) <- c("rain", "soil")
  x$X_hist <- x$X
  x
}
direct_gaussian_settings <- function(enabled = TRUE, features = c("soil", "rain")) list(enabled = enabled, feature_names = features, prior_variance = 0.7, discount = 0.9999)
direct_gaussian_constants <- function(mode = "keep", enabled = TRUE) {
  cst <- direct_gaussian_env$model_audit_gaussian_constants(mode, max_iter = 1L)
  cst$direct_regression <- direct_gaussian_settings(enabled)
  cst
}

test_that("disabled Gaussian models exactly retain legacy builder outputs", {
  x <- direct_gaussian_inputs()
  cst <- direct_gaussian_constants(enabled = FALSE)
  expect_identical(direct_gaussian_env$ndlm_exact_build_registry(x, cst), direct_gaussian_env$ndlm_exact_build_legacy_registry(x, cst))
  u <- direct_gaussian_env$ndlm_univar_theory_constants()
  u$direct_regression <- list(enabled = FALSE)
  expect_identical(direct_gaussian_env$ndlm_univar_build_model_sequences(x, u), direct_gaussian_env$ndlm_univar_build_legacy_model_sequences(x, u))
})

test_that("M state blocks and changing direct loadings match independent coordinates", {
  x <- direct_gaussian_inputs()
  for (mode in c("keep", "drop")) {
    reg <- direct_gaussian_env$ndlm_exact_build_registry(x, direct_gaussian_constants(mode))
    expect_identical(reg$hist_dim, 26L)
    expect_identical(reg$idx_hist$beta, 8:9)
    expect_identical(reg$idx_hist$transfer, 10:12)
    expect_identical(reg$idx_hist$delta_glofas, 13:19)
    expect_identical(reg$idx_hist$delta_nws, 20:26)
    expect_equal(reg$hist_obs_by_time$usgs[, 8:9], unname(x$X[, c("soil", "rain")]))
    expect_equal(reg$hist_G_list[[2]][10, 10:12], unname(c(.98, x$X[2, ])))
    expect_equal(reg$hist_G_list[[2]][8:9, 8:9], diag(2))
    expect_equal(reg$C0[8:9, 8:9], diag(.7, 2))
    dims <- if (mode == "keep") c(26L, 26L, 19L, 19L) else c(23L, 23L, 16L, 16L)
    expect_identical(reg$state_dim_by_lead$state_dim, dims)
    for (k in 1:4) {
      cur <- reg$lead_specs[[k]]
      expect_equal(cur$h_usgs[cur$idx_beta], unname(x$X_future[k, c("soil", "rain")]))
      expect_equal(reg$forecast_G[[k]][cur$idx_beta, 8:9], diag(2))
      expect_identical(length(cur$idx_transfer), if (mode == "keep") 3L else 0L)
      expect_true(all(is.finite(cur$hist_to_fore_idx)))
    }
    expect_equal(reg$forecast_G[[3]][reg$lead_specs[[3]]$idx_delta$glofas, reg$lead_specs[[2]]$idx_delta$glofas], reg$G_base)
  }
})

test_that("M uses time-specific historical and forecast rows in the complete sequence", {
  x <- direct_gaussian_inputs()
  for (mode in c("keep", "drop")) {
    cst <- direct_gaussian_constants(mode)
    reg <- direct_gaussian_env$ndlm_exact_build_registry(x, cst)
    tau <- c(usgs = 2, glofas = 3, nws = 5)
    h <- direct_gaussian_env$ndlm_exact_hist_forward_pass(x, reg, tau, cst)
    seq <- direct_gaussian_env$ndlm_exact_build_unified_sequence(x, reg, tau, h$Q_hist, lapply(reg$lead_specs, function(s) diag(.1, s$state_dim)))
    for (t in seq_len(x$T)) for (j in seq_along(seq$sources[[t]])) expect_equal(seq$H[[t]][j, 8:9], unname(x$X[t, c("soil", "rain")]))
    for (k in 1:4) for (j in seq_along(seq$sources[[x$T+k]])) expect_equal(seq$H[[x$T+k]][j, 8:9], unname(x$X_future[k, c("soil", "rain")]))
    sm <- direct_gaussian_env$ndlm_exact_state_sequence_smoother(seq, "r", cst)
    ref <- direct_gaussian_env$model_audit_gaussian_batch(seq)
    expect_equal(unlist(sm$smooth_mean), unlist(ref$smooth_mean), tolerance = 2e-7)
    expect_equal(unlist(sm$smooth_cov), unlist(ref$smooth_cov), tolerance = 2e-7)
    expect_equal(unlist(sm$lag_cov_next), unlist(ref$lag_cov_next), tolerance = 2e-7)
    summary <- direct_gaussian_env$ndlm_exact_collect_state_summaries(seq, sm, reg, c(usgs=.5, glofas=.3, nws=.2), x, cst)
    for (t in seq_len(x$T)) {
      ht <- reg$hist_obs_by_time$usgs[t, ]
      expect_equal(summary$hist_mu_usgs[t], sum(ht * ref$smooth_mean[[t]]), tolerance = 2e-7)
      expect_equal(summary$hist_y_var[t], drop(ht %*% ref$smooth_cov[[t]] %*% ht) + .5, tolerance = 2e-7)
    }
  }
})

test_that("U adds direct coefficients without changing conditional NIG scaling", {
  x <- direct_gaussian_inputs()
  cst <- direct_gaussian_env$ndlm_univar_theory_constants()
  cst$direct_regression <- direct_gaussian_settings(features = "soil")
  cst$kalman_backend <- "r"
  model <- direct_gaussian_env$ndlm_univar_build_model_sequences(x, cst)
  expect_identical(model$p_total, 11L)
  expect_equal(model$F_hist[, 8], x$X[, "soil"])
  expect_equal(model$F_future[, 8], x$X_future[, "soil"])
  expect_equal(model$C0_star[8, 8], .7)
  expect_equal(model$G_hist[8, 8, ], rep(1, x$T))
  expect_equal(model$G_hist[9, 9:11, 2], unname(c(cst$lambda, x$X[2, ])))
  step <- direct_gaussian_env$ndlm_univar_filter_step(model$F_hist[1, ], model$G_hist[, , 1], matrix(0, model$p_total, model$p_total), x$y[1], model$m0, model$C0_star, 20, 3, backend = "r", stabilization = cst$stabilization)
  a <- drop(model$G_hist[, , 1] %*% model$m0)
  R <- model$G_hist[, , 1] %*% model$C0_star %*% t(model$G_hist[, , 1])
  f <- sum(model$F_hist[1, ] * a)
  q <- drop(model$F_hist[1, ] %*% R %*% model$F_hist[1, ]) + 1
  expect_equal(step$f, f, tolerance = 1e-7)
  expect_equal(step$Q_scale, 3*q, tolerance = 1e-7)
  expect_equal(step$S, (20*3 + (x$y[1]-f)^2/q)/21, tolerance = 1e-7)
  expect_identical(model$state_specification$gaussian_prior_scaling, "conditional_on_common_sigma2")
})

test_that("Gaussian forecast component uncertainty retains cross terms", {
  x <- direct_gaussian_inputs()
  reg <- direct_gaussian_env$ndlm_exact_build_registry(x, direct_gaussian_constants("drop"))
  spec <- reg$lead_specs[[1]]
  h <- spec$h_usgs
  C <- diag(spec$state_dim)
  C[1, 8] <- C[8, 1] <- .3
  direct <- h; direct[-spec$idx_beta] <- 0
  base <- h - direct
  expect_equal(drop(h %*% C %*% h), drop(base %*% C %*% base + direct %*% C %*% direct + 2*base %*% C %*% direct))
  expect_gt(abs(drop(h %*% C %*% h) - drop(base %*% C %*% base + direct %*% C %*% direct)), .01)
})

test_that("bounded Gaussian fits persist complete loadings and specification", {
  x <- direct_gaussian_inputs()
  for (mode in c("keep", "drop")) {
    capture.output(fit <- direct_gaussian_env$ndlm_exact_fit(x, direct_gaussian_constants(mode)))
    expect_identical(fit$model_specification$specification_id, "direct_transfer_v1")
    expect_identical(fit$new_theta$covariate_state, fit$model_specification)
    expect_identical(fit$new_theta$history_gauge_loading, fit$state_registry$hist_obs_by_time$usgs)
    expect_identical(fit$iterations_completed, 1L)
    expect_false(fit$converged)
    packed <- direct_gaussian_env$ndlm_theory_pack_compat_outputs(fit)
    saved <- get("new.theta.out_50_NDLM_synth_DISC", packed)
    for (k in 1:4) expect_identical(saved$forecast_gauge_loading[[k]], fit$state_registry$lead_specs[[k]]$h_usgs)
  }
  cst <- direct_gaussian_env$ndlm_univar_theory_constants()
  cst$direct_regression <- direct_gaussian_settings()
  cst$kalman_backend <- "r"; cst$n_draws <- 4L
  fit <- direct_gaussian_env$ndlm_univar_run_closed_form(x, cst)
  expect_identical(fit$model_specification$specification_id, "direct_transfer_v1")
  expect_true(all(is.finite(fit$y_fore_draws)))
  expect_equal(fit$new_theta$history_gauge_loading[, 8:9], unname(x$X[, c("soil", "rain")]))
  expect_equal(dim(fit$y_fore_draws), c(4L, 4L))
})

test_that("input pulse timing and the lambda-zero identification limit are explicit", {
  x <- direct_gaussian_inputs()
  x$X_hist[,] <- 0; x$X_future[,] <- 0
  x$X_hist[1, "rain"] <- 1
  cst <- direct_gaussian_env$ndlm_univar_theory_constants()
  cst$direct_regression <- direct_gaussian_settings(features = "rain")
  cst$lambda <- .8
  model <- direct_gaussian_env$ndlm_univar_build_model_sequences(x, cst)
  state <- numeric(model$p_total)
  state[8] <- 2 # beta_rain
  state[10] <- 3 # psi_rain (zeta = 9)
  response <- numeric(x$T)
  for (t in seq_len(x$T)) {
    state <- drop(model$G_hist[, , t] %*% state)
    response[t] <- sum(model$F_hist[t, ] * state)
  }
  expect_equal(response, c(5, 3*.8^(seq_len(x$T-1))), tolerance = 1e-12)
  cst$lambda <- 0
  model <- direct_gaussian_env$ndlm_univar_build_model_sequences(x, cst)
  contribution <- matrix(0, x$T, 2)
  for (j in 1:2) {
    state <- numeric(model$p_total); state[c(8,10)[j]] <- 1
    for (t in seq_len(x$T)) {
      state <- drop(model$G_hist[, , t] %*% state)
      contribution[t,j] <- sum(model$F_hist[t, ] * state)
    }
  }
  expect_equal(contribution[,1], contribution[,2])
  expect_identical(qr(contribution)$rank, 1L)
})

test_that("M supports unequal named direct and transfer features with no source beta clones", {
  x <- direct_gaussian_inputs()
  x$X_direct_hist <- cbind(soil = x$X[,"soil"], rain = x$X[,"rain"], product = x$X[,"soil"]*x$X[,"rain"])
  x$X_direct_future <- cbind(soil = x$X_future[,"soil"], rain = x$X_future[,"rain"], product = x$X_future[,"soil"]*x$X_future[,"rain"])
  cst <- direct_gaussian_constants("drop")
  cst$direct_regression$feature_names <- c("product", "rain", "soil")
  reg <- direct_gaussian_env$ndlm_exact_build_registry(x,cst)
  expect_identical(reg$hist_dim,27L)
  expect_identical(reg$idx_hist$beta,8:10)
  expect_identical(length(reg$idx_hist$delta_glofas),7L)
  expect_identical(length(reg$idx_hist$delta_nws),7L)
  expect_equal(reg$hist_obs_by_time$usgs[,8:10], unname(x$X_direct_hist[,c("product","rain","soil")]))
  expect_identical(reg$state_dim_by_lead$state_dim,c(24L,24L,17L,17L))
  for(k in 1:4) expect_equal(reg$lead_specs[[k]]$h_usgs[8:10],unname(x$X_direct_future[k,c("product","rain","soil")]))
})
