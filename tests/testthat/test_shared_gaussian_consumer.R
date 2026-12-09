# Shared-array to actual Gaussian inference; synthetic cases only.
sgc_root <- normalizePath(testthat::test_path("..", ".."))
for (f in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R",
  "shared_model_inputs.R", "shared_gaussian_consumer.R"))
  source(file.path(sgc_root, "R/calibration", f))
source(file.path(sgc_root, "R/model_audit/shared_consumer_fixture.R"))
sgc_owner <- shared_gaussian_owner(sgc_root)
sys.source(file.path(sgc_root, "R/model_audit/gaussian_reference.R"), sgc_owner)
sgc_controls <- shared_gaussian_fixture_controls(max_iter = 1L, n_draws = 4L)
sgc_settings <- list(enabled = TRUE, feature_names = c("SOIL", "PPT"),
  prior_variance = .7, discount = .9999)
sgc_fixture <- function(type = "complete", n_history = 16L) {
  f <- shared_model_fixture(n_history, missing = identical(type, "masked"))
  if (type %in% c("gauge_absent", "all_absent")) {
    sources <- if (type == "gauge_absent") "gauge" else c("gauge", "nwm", "glofas")
    for (source in sources) {
      f$history[[paste0(source, "_cms")]] <- NA_real_
      f$history[[paste0(source, "_observed")]] <- FALSE
    }
    f$view <- shared_inputs_prepare_v2(f$history, f$weather_members, f$view$origin,
      history_start = f$history$date[1], synthetic_fixture = TRUE)
    f$products <- shared_inputs_attach_products_v2(f$view, f$nwm_members, f$glofas_members)
  }
  f
}
sgc_max_error <- function(x, y) max(abs(unlist(x) - unlist(y)))

testthat::test_that("shared Gaussian entry point is bounded and explicitly synthetic", {
  f <- sgc_fixture()
  f$view$synthetic_fixture <- FALSE
  testthat::expect_error(shared_gaussian_fit(f$view, f$products, "N-U-T1",
    sgc_settings, sgc_controls, sgc_root), "synthetic fixtures only")
  testthat::expect_error(shared_gaussian_fixture_controls(max_iter = 5), "1..4")
  testthat::expect_error(shared_gaussian_fixture_controls(n_draws = 100), "4..64")
  testthat::expect_error(shared_gaussian_fixture_controls(seed = -1), "seed")
  controls <- sgc_controls; controls$lambda <- .95
  testthat::expect_error(shared_gaussian_constants(sgc_owner, "N-U-T1",
    sgc_settings, controls), "exact declared")
  testthat::expect_error(shared_gaussian_constants(sgc_owner, "AL-U-T1",
    sgc_settings, sgc_controls), "Unknown Gaussian")
})

testthat::test_that("constructors ignore and restore ambient production controls and output paths", {
  old <- Sys.getenv(c("NDLM_LAMBDA", "NDLM_OUT_DIR"), unset = NA_character_)
  on.exit({
    Sys.unsetenv(c("NDLM_LAMBDA", "NDLM_OUT_DIR"))
    present <- !is.na(old); if (any(present)) do.call(Sys.setenv, as.list(old[present]))
  })
  path <- tempfile("no-gaussian-output-")
  Sys.setenv(NDLM_LAMBDA = ".2", NDLM_OUT_DIR = path)
  cst <- shared_gaussian_environment(sgc_root, function()
    shared_gaussian_constants(sgc_owner, "N-M-T1", sgc_settings, sgc_controls))
  testthat::expect_identical(cst$lambda, .98)
  testthat::expect_identical(Sys.getenv("NDLM_LAMBDA"), ".2")
  testthat::expect_false(file.exists(path))
  testthat::expect_error(shared_gaussian_environment(sgc_root, function() stop("fixture error")), "fixture error")
  testthat::expect_identical(Sys.getenv("NDLM_OUT_DIR"), path)
})

testthat::test_that("named Gaussian channels consume exactly their distinct observations", {
  f <- sgc_fixture("masked")
  x <- shared_model_inputs(f$view, f$products, "N-M-T1", sgc_settings, repo_root = sgc_root)
  testthat::expect_identical(x$y, unname(f$view$observations$log1p_cms[, "gauge"]))
  for (pair in list(c("usgs", "gauge"), c("nws", "nwm"), c("glofas", "glofas")))
    testthat::expect_identical(x$retros[[pair[1]]],
      unname(f$view$observations$log1p_cms[, pair[2]]))
  testthat::expect_identical(unname(x$forecast$nws_members),
    unname(f$products$log1p_members_padded$nwm))
  testthat::expect_identical(unname(x$forecast$glofas_members),
    unname(f$products$products$glofas$log1p_members_cms))
  testthat::expect_identical(x$X_hist, f$view$features$X_history)
  testthat::expect_identical(x$X_future, f$view$features$X_future)
})

testthat::test_that("shared complete masked and absent gauge filtering matches independent NIG arithmetic", {
  for (type in c("complete", "masked", "gauge_absent")) {
    f <- sgc_fixture(type)
    x <- shared_model_inputs(f$view, f$products, "N-U-T1", sgc_settings, repo_root = sgc_root)
    cst <- shared_gaussian_environment(sgc_root, function()
      shared_gaussian_constants(sgc_owner, "N-U-T1", sgc_settings, sgc_controls))
    model <- sgc_owner$ndlm_univar_build_model_sequences(x, cst)
    ref <- shared_gaussian_univariate_reference(model, cst)
    out <- sgc_owner$ndlm_univar_filter_forward(y = model$y, F_mat = model$F_hist,
      G_array = model$G_hist, W_star_array = NULL, discount_mat = model$discount_mat,
      m0 = model$m0, C0_star = model$C0_star, n0 = cst$n0, S0 = cst$S0,
      backend = "r", stabilization = cst$stabilization)
    for (key in names(ref)) testthat::expect_lt(sgc_max_error(out[[key]], ref[[key]]), 1e-8)
    testthat::expect_equal(out$n, cst$n0 + cumsum(!is.na(x$y)))
    for (t in which(is.na(x$y))) {
      testthat::expect_identical(out$m[, t], out$a[, t])
      testthat::expect_identical(out$C_star[, , t], out$R_star[, , t])
    }
    fc <- sgc_owner$ndlm_univar_forecast_h(model$F_future, model$G_future, NULL,
      model$discount_mat, out$m[, ncol(out$m)], out$C_star[, , ncol(out$m)],
      tail(out$n, 1), tail(out$S, 1), backend = "r", stabilization = cst$stabilization)
    m <- out$m[, ncol(out$m)]; C <- out$C_star[, , ncol(out$m)]
    for (k in 1:28) {
      G <- model$G_future[, , k]; m <- drop(G %*% m)
      P <- G %*% C %*% t(G); C <- P + model$discount_mat*P
      testthat::expect_lt(sgc_max_error(fc$a[, k+1], m), 1e-8)
      testthat::expect_lt(sgc_max_error(fc$R_star[, , k+1], C), 1e-8)
      testthat::expect_equal(fc$f[k], sum(model$F_future[k, ]*m), tolerance = 1e-8)
    }
  }
})

testthat::test_that("shared masked multivariate posterior agrees with independent joint precision", {
  for (mode in c("N-M-T0", "N-M-T1")) for (type in c("complete", "masked", "all_absent")) {
    f <- sgc_fixture(type, n_history = 16L)
    x <- shared_model_inputs(f$view, f$products, mode, sgc_settings, repo_root = sgc_root)
    # Four-day component oracle; the actual baseline fits retain all 28 days.
    x$forecast$K_vec <- c(nws = 2L, glofas = 4L)
    x$forecast$K_max <- x$forecast$K <- 4L; x$forecast$K_overlap <- 2L
    x$forecast$K_cap <- 4L; x$forecast$nws_len <- 2L; x$forecast$glofas_len <- 4L
    x$forecast$nws_members <- x$forecast$nws_members[1:4, , drop = FALSE]
    x$forecast$nws_members[3:4, ] <- NA_real_
    x$forecast$glofas_members <- x$forecast$glofas_members[1:4, , drop = FALSE]
    x$forecast$nws <- x$forecast$nws[1:2]; x$forecast$glofas <- x$forecast$glofas[1:4]
    x$X_future <- x$X_direct_future <- x$X_future[1:4, , drop = FALSE]
    cst <- shared_gaussian_environment(sgc_root, function()
      shared_gaussian_constants(sgc_owner, mode, sgc_settings, sgc_controls))
    r <- sgc_owner$ndlm_exact_build_registry(x, cst)
    h <- sgc_owner$ndlm_exact_hist_forward_pass(x, r, c(usgs = 2, nws = 3, glofas = 5), cst)
    s <- sgc_owner$ndlm_exact_build_unified_sequence(x, r, c(usgs = 2, nws = 3, glofas = 5),
      h$Q_hist, lapply(r$lead_specs, function(z) diag(.08, z$state_dim)))
    out <- sgc_owner$ndlm_exact_state_sequence_smoother(s, "r", cst)
    ref <- sgc_owner$model_audit_gaussian_batch(s)
    for (key in c("smooth_mean", "smooth_cov", "lag_cov_next"))
      testthat::expect_lt(sgc_max_error(out[[key]], ref[[key]]) /
        (1 + max(abs(unlist(ref[[key]])))), 3e-7)
    sigma <- sgc_owner$ndlm_exact_sigma_update(s, out, c("usgs", "nws", "glofas"), cst)
    expected <- c(usgs = sum(!is.na(x$retros$usgs)),
      nws = sum(!is.na(x$retros$nws)) + 2L*7L,
      glofas = sum(!is.na(x$retros$glofas)) + 4L*51L)
    testthat::expect_equal(sigma$counts, expected)
    manual_sse <- c(usgs = 0, nws = 0, glofas = 0)
    for (t in seq_along(s$y)) if (length(s$y[[t]])) {
      error <- s$y[[t]] - drop(s$H[[t]] %*% ref$smooth_mean[[t]])
      uncertainty <- rowSums((s$H[[t]] %*% ref$smooth_cov[[t]])*s$H[[t]])
      for (source in names(manual_sse)) manual_sse[source] <- manual_sse[source] +
        sum((error^2 + uncertainty)[s$sources[[t]] == source])
    }
    testthat::expect_equal(sigma$shape, cst$a_sigma + expected/2)
    testthat::expect_equal(sigma$rate, cst$b_sigma + manual_sse/2, tolerance = 3e-7)
    for (t in which(lengths(s$y[seq_len(x$T)]) == 0L)) {
      testthat::expect_equal(out$filter_mean[[t]], out$pred_mean[[t]], tolerance = 1e-12)
      testthat::expect_equal(out$filter_cov[[t]], out$pred_cov[[t]], tolerance = 1e-10)
    }
  }
})

testthat::test_that("direct regression survives M-T0 and NWM structural day-nine absence", {
  f <- sgc_fixture("masked")
  for (variant in c("N-M-T0", "N-M-T1")) {
    x <- shared_model_inputs(f$view, f$products, variant, sgc_settings, repo_root = sgc_root)
    cst <- shared_gaussian_environment(sgc_root, function()
      shared_gaussian_constants(sgc_owner, variant, sgc_settings, sgc_controls))
    r <- sgc_owner$ndlm_exact_build_registry(x, cst)
    testthat::expect_length(r$idx_hist$transfer, 3L)
    testthat::expect_length(r$idx_hist$beta, 2L)
    h <- sgc_owner$ndlm_exact_hist_forward_pass(x, r, c(usgs = 2, nws = 3, glofas = 5), cst)
    s <- sgc_owner$ndlm_exact_build_unified_sequence(x, r, c(usgs = 2, nws = 3, glofas = 5),
      h$Q_hist, lapply(r$lead_specs, function(z) diag(.08, z$state_dim)))
    testthat::expect_length(s$y[[x$T+8L]], 58L)
    testthat::expect_length(s$y[[x$T+9L]], 51L)
    testthat::expect_false("nws" %in% s$sources[[x$T+9L]])
    for (k in c(1L, 8L, 9L, 28L)) {
      spec <- r$lead_specs[[k]]
      testthat::expect_length(spec$idx_transfer, if (variant == "N-M-T0") 0L else 3L)
      testthat::expect_length(spec$idx_beta, 2L)
      testthat::expect_equal(spec$h_usgs[spec$idx_beta],
        unname(x$X_future[k, c("SOIL", "PPT")]))
    }
  }
})
