for (file in c("00_constants.R", "02_model_spec.R", "03_vb_updates.R", "07_state_registry.R", "08_vb_cavi_exact.R")) {
  source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_main", file))
}
source(testthat::test_path("..", "..", "R", "model_audit", "gaussian_reference.R"))

audit_core_constants <- model_audit_gaussian_constants
audit_core_inputs <- model_audit_gaussian_inputs

audit_core_rectangular_sequence <- function() {
  list(m0 = c(0.2, -0.3), C0 = matrix(c(1.1, 0.15, 0.15, 0.7), 2L),
       G = list(NULL, matrix(c(0.9, 0.1, -0.2, 1.05), 2L), matrix(c(1, -0.4), 1L)),
       Q = list(NULL, matrix(c(0.3, 0.04, 0.04, 0.2), 2L), matrix(0.25, 1L)),
       y = list(c(0.4, -0.2), 0.8, c(0.7, 1.1)),
       H = list(matrix(c(1, 0.2, -0.3, 1), 2L, byrow = TRUE), matrix(c(0.7, 1), 1L), matrix(c(1, 2), 2L)),
       R = list(c(0.4, 0.6), 0.3, c(0.2, 0.7)),
       sources = list(c("usgs", "nws"), "glofas", c("usgs", "glofas")), T = 1L, K_max = 2L)
}

test_that("forecast member observation rows retain the full source loading in both modes", {
  inputs <- audit_core_inputs()
  for (mode in c("keep", "drop")) {
    cst <- audit_core_constants(mode)
    reg <- ndlm_exact_build_registry(inputs, cst)
    hist <- ndlm_exact_hist_forward_pass(inputs, reg, c(usgs = 2, glofas = 3, nws = 5), cst)
    q <- lapply(reg$lead_specs, function(s) diag(0.1, s$state_dim))
    seq <- ndlm_exact_build_unified_sequence(inputs, reg, c(usgs = 2, glofas = 3, nws = 5), hist$Q_hist, q)
    for (k in seq_len(reg$K_max)) {
      z <- inputs$T + k
      for (src in reg$lead_specs[[k]]$active_sources) {
        rows <- which(seq$sources[[z]] == src)
        h <- reg$lead_specs[[k]][[paste0("h_", src)]]
        expect_equal(seq$H[[z]][rows, , drop = FALSE], matrix(rep(h, times = length(rows)), nrow = length(rows), byrow = TRUE))
        # Distinctive coordinate values detect misplaced zeros and repeated ones.
        state <- seq_along(h) ^ 2
        expect_equal(as.numeric(seq$H[[z]][rows, , drop = FALSE] %*% state), rep(sum(h * state), length(rows)))
        expect_equal(unname(seq$R[[z]][rows]), rep(1 / c(usgs = 2, glofas = 3, nws = 5)[[src]], length(rows)))
      }
    }
    expect_length(hist$Q_hist, inputs$T)
    expect_null(hist$Q_hist[[1L]])
    expect_length(seq$G, inputs$T + reg$K_max)
    expect_length(seq$Q, inputs$T + reg$K_max)
  }
})

test_that("active time-varying smoother agrees with an independent joint precision posterior", {
  seq <- audit_core_rectangular_sequence()
  ref <- model_audit_gaussian_batch(seq)
  cst <- audit_core_constants()
  for (backend in c("r", "cpp")) {
    if (backend == "cpp") skip_if_not_installed("RcppArmadillo")
    sm <- ndlm_exact_state_sequence_smoother(seq, backend, cst)
    expect_equal(sm$state_dim, c(2L, 2L, 1L))
    for (t in seq_along(seq$y)) {
      expect_equal(as.numeric(sm$smooth_mean[[t]]), ref$smooth_mean[[t]], tolerance = 1e-7)
      expect_equal(sm$smooth_cov[[t]], ref$smooth_cov[[t]], tolerance = 1e-7)
      expect_equal(sm$lag_cov_next[[t]], ref$lag_cov_next[[t]], tolerance = 1e-7)
    }
  }
})

test_that("expected residual and innovation moments agree with full Gaussian posterior", {
  seq <- audit_core_rectangular_sequence()
  ref <- model_audit_gaussian_batch(seq)
  cst <- audit_core_constants()
  cst$a_sigma <- 2.4
  cst$b_sigma <- 0.7
  sm <- ndlm_exact_state_sequence_smoother(seq, "r", cst)
  upd <- ndlm_exact_sigma_update(seq, sm, c("usgs", "nws", "glofas"), cst)
  sums <- c(usgs = 0, nws = 0, glofas = 0)
  counts <- c(usgs = 0L, nws = 0L, glofas = 0L)
  for (t in seq_along(seq$y)) {
    residual <- as.numeric(seq$y[[t]] - seq$H[[t]] %*% ref$smooth_mean[[t]])
    expected <- residual ^ 2 + diag(seq$H[[t]] %*% ref$smooth_cov[[t]] %*% t(seq$H[[t]]))
    for (j in seq_along(residual)) {
      src <- seq$sources[[t]][j]
      sums[src] <- sums[src] + expected[j]
      counts[src] <- counts[src] + 1L
    }
  }
  expect_equal(upd$sse, sums, tolerance = 1e-8)
  expect_equal(upd$counts, counts)
  expect_equal(upd$shape, cst$a_sigma + counts / 2)
  expect_equal(upd$rate, cst$b_sigma + sums / 2, tolerance = 1e-8)
  scat <- ndlm_exact_forecast_scatter(seq, sm, list(K_max = 2L), cst)
  for (k in 1:2) expect_equal(scat[[k]], model_audit_gaussian_innovation(ref, seq, k + 1L), tolerance = 1e-8)
})

test_that("IG precision and IW pseudo-covariance match their declared moments", {
  cst <- audit_core_constants()
  shape <- c(usgs = 3.4, nws = 5)
  rate <- c(usgs = 1.7, nws = 2.3)
  expect_equal(ndlm_exact_sigma_mean(shape, rate), rate / (shape - 1))
  expect_equal(ndlm_exact_sigma_precision(shape, rate), shape / rate)
  expect_equal(ndlm_exact_sigma_mean(c(1.5, 2), c(3, 4)), c(6, 4))
  expect_equal(ndlm_exact_sigma_mean(0.8, 3), Inf)
  s <- matrix(c(2, 0.3, 0.3, 1.5), 2L)
  nu <- 9
  ep <- ndlm_exact_iw_expected_precision(nu, s, cst)
  expect_equal(ep, nu * solve(s), tolerance = 1e-8)
  expect_equal(ndlm_exact_iw_pseudo_cov(nu, s, cst), solve(ep), tolerance = 1e-8)
  expect_gt(max(abs(s / (nu - nrow(s) - 1) - s / nu)), 0.01)
})

test_that("Gaussian sampling uses a lower square root for non-diagonal covariance", {
  s <- matrix(c(4, 1.2, 1.2, 1), 2L)
  root <- ndlm_theory_safe_chol(s)
  expect_equal(tcrossprod(root), s, tolerance = 1e-12)
  expect_equal(root[upper.tri(root)], 0)
  mean <- matrix(c(0.3, -0.5), 2L, 1L)
  draws <- ndlm_theory_state_draws(mean, array(s, c(2L, 2L, 1L)), 8L, seed = 812L)
  set.seed(812L)
  expected <- mean[, 1L] + t(chol(s)) %*% matrix(rnorm(16L), 2L)
  expect_equal(draws[, 1L, ], expected, tolerance = 1e-12)
})

test_that("source relabeling preserves the fixed Gaussian posterior", {
  seq <- audit_core_rectangular_sequence()
  original <- model_audit_gaussian_batch(seq)
  for (t in seq_along(seq$y)) {
    perm <- rev(seq_along(seq$y[[t]]))
    seq$y[[t]] <- seq$y[[t]][perm]
    seq$H[[t]] <- seq$H[[t]][perm, , drop = FALSE]
    seq$R[[t]] <- seq$R[[t]][perm]
  }
  reordered <- ndlm_exact_state_sequence_smoother(seq, "r", audit_core_constants())
  expect_equal(unlist(reordered$smooth_mean), unlist(original$smooth_mean), tolerance = 1e-8)
  expect_equal(unlist(reordered$smooth_cov), unlist(original$smooth_cov), tolerance = 1e-8)
})

test_that("partial objective uses the configured IG prior without claiming a full ELBO", {
  seq <- audit_core_rectangular_sequence()
  cst <- audit_core_constants()
  sm <- ndlm_exact_state_sequence_smoother(seq, "r", cst)
  shape <- c(usgs = 3, nws = 4, glofas = 5)
  rate <- c(usgs = 0.8, nws = 1.2, glofas = 2.1)
  base <- ndlm_exact_objective_proxy(seq, sm, NULL, shape, rate, list(), cst)
  changed <- cst
  changed$a_sigma <- 2.4
  changed$b_sigma <- 0.7
  other <- ndlm_exact_objective_proxy(seq, sm, NULL, shape, rate, list(), changed)
  elog <- log(rate) - digamma(shape)
  prior_expectation <- function(a, b) {
    sum(a * log(b) - lgamma(a) - (a + 1) * elog - b * shape / rate)
  }
  expect_equal(other - base,
               prior_expectation(changed$a_sigma, changed$b_sigma) - prior_expectation(cst$a_sigma, cst$b_sigma),
               tolerance = 1e-10)
})

test_that("active tiny T0 and T1 fits retain explicit objective and factor consistency", {
  inputs <- audit_core_inputs()
  for (mode in c("drop", "keep")) {
    cst <- audit_core_constants(mode, max_iter = 1L)
    capture.output(fit <- ndlm_exact_fit(inputs, cst))
    expect_equal(fit$iterations_completed, 1L)
    expect_false(fit$converged)
    expect_equal(fit$convergence_reason, "max_iter_reached")
    expect_equal(fit$forecast_transfer_mode, mode)
    expect_equal(fit$new_theta$internal_scale, "log1p_cms")
    expect_equal(fit$new_theta$forecast_covariance_type, "gaussian_covariance")
    expect_equal(fit$new_theta$forecast_gauge_loading, lapply(fit$state_registry$lead_specs, function(spec) as.numeric(spec$h_usgs)))
    expect_true(all(is.finite(fit$new_theta$sm)))
    expect_equal(fit$state_dim_by_lead$state_dim, if (mode == "keep") c(24L, 24L, 17L, 17L) else c(21L, 21L, 14L, 14L))
    # A completed sweep updates variance factors after the state factor. The
    # returned state must be refreshed under the factors actually returned.
    expect_equal(fit$objective_type, "partial_objective_proxy")
    expect_true(fit$state_factor_consistency$final_state_refreshed)
    wf <- fit$variational_factors$forecast_covariance
    tau <- fit$sigma_shape / fit$sigma_rate
    hist <- ndlm_exact_hist_forward_pass(inputs, fit$state_registry, tau, cst)
    q <- lapply(wf, function(f) f$S / f$nu)
    seq <- ndlm_exact_build_unified_sequence(inputs, fit$state_registry, tau, hist$Q_hist, q)
    independently_refreshed <- ndlm_exact_state_sequence_smoother(seq, "r", cst)
    expect_equal(fit$new_theta$sm, do.call(cbind, independently_refreshed$smooth_mean[seq_len(inputs$T)]), tolerance = 1e-8)
    gauge <- fit$state_registry$hist_obs$usgs
    for (method in c("pred", "filter", "smooth")) {
      mean_field <- c(pred = "y_predicted_one_step", filter = "y_filtered", smooth = "y_smoothed")[[method]]
      var_field <- c(pred = "var_predicted_one_step", filter = "var_filtered", smooth = "var_smoothed")[[method]]
      expected_mean <- vapply(seq_len(inputs$T), function(t) {
        sum(gauge * independently_refreshed[[paste0(method, "_mean")]][[t]])
      }, numeric(1))
      expected_var <- vapply(seq_len(inputs$T), function(t) {
        as.numeric(t(gauge) %*% independently_refreshed[[paste0(method, "_cov")]][[t]] %*% gauge) + fit$sigma_by_source[["usgs"]]
      }, numeric(1))
      expect_equal(fit$fit_diagnostics[[mean_field]], expected_mean, tolerance = 1e-8)
      expect_equal(fit$fit_diagnostics[[var_field]], expected_var, tolerance = 1e-8)
    }
    expect_gt(max(abs(fit$fit_diagnostics$y_predicted_one_step - fit$fit_diagnostics$y_smoothed)), 1e-6)
    for (k in seq_len(4L)) {
      segment <- if (k <= 2L) 1L else 2L
      position <- if (k <= 2L) k else k - 2L
      expect_equal(fit$new_theta$sm_ens[[segment]][, position], as.numeric(independently_refreshed$smooth_mean[[inputs$T + k]]), tolerance = 1e-8)
      expect_equal(fit$new_theta$sC_ens[[segment]][, , position], independently_refreshed$smooth_cov[[inputs$T + k]], tolerance = 1e-8)
    }
    expect_gt(fit$state_factor_consistency$sigma_mean_update_max_relative, 0)
    expect_true(is.finite(fit$state_factor_consistency$forecast_cov_update_max_relative))
    for (segment in 1:2) {
      set.seed(cst$seed + 20L + segment)
      means <- fit$new_theta$sm_ens[[segment]]
      covs <- fit$new_theta$sC_ens[[segment]]
      for (k in seq_len(ncol(means))) {
        z <- matrix(rnorm(nrow(means) * cst$n_draws), nrow(means))
        expected <- means[, k] + t(chol(covs[, , k])) %*% z
        expect_equal(fit$samp_theta_ens[[segment]]$samp_theta[, k, ], expected, tolerance = 1e-8)
      }
    }
  }
})
