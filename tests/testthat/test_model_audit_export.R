# Extract only the pure nested export helpers, never the fit-stage controller.
audit_export_helpers <- function() {
  e <- new.env(parent = globalenv())
  wanted <- c("ndlm_cov_stabilize_matrix_for_export", "ndlm_cov_harden_array_for_export",
              "ndlm_cov_diag_one", "ndlm_cov_harden_rdata")
  walk <- function(x) {
    if (is.call(x) && identical(x[[1L]], as.name("<-")) &&
        is.symbol(x[[2L]]) && as.character(x[[2L]]) %in% wanted) eval(x, e)
    if (is.call(x) && identical(x[[1L]], as.name("function"))) {
      walk(x[[3L]])
    } else if (is.expression(x) || is.call(x)) {
      for (i in seq_along(x)) {
        # Empty indexing arguments in unrelated expressions are not bodies.
        tryCatch(walk(x[[i]]), missingArgError = function(e) NULL)
      }
    }
  }
  walk(parse(testthat::test_path("..", "..", "R", "unified", "stages", "stage_fit.R")))
  stopifnot(all(vapply(wanted, exists, logical(1), envir = e, inherits = FALSE)))
  e
}

test_that("changed forecast covariances invalidate cached mean draws", {
  e <- audit_export_helpers()
  p <- tempfile(fileext = ".RData")
  on.exit(unlink(p), add = TRUE)
  obj <- list(sC = array(diag(2), c(2, 2, 1)),
              sm_ens = list(matrix(0, 2, 1)),
              sC_ens = list(array(diag(c(-0.1, 0.2)), c(2, 2, 1))),
              forecast_mean_draws_loglog1p = matrix(1, 8, 1),
              forecast_gauge_loading = list(c(1, 1)))
  saved <- new.env(parent = emptyenv())
  assign("new.theta.out_50_NDLM_synth_DISC", obj, saved)
  save(list = ls(saved), file = p, envir = saved)
  out <- e$ndlm_cov_harden_rdata(p, 1e-6, 1e5, 0)
  loaded <- new.env(parent = emptyenv()); load(p, loaded)
  fixed <- loaded$new.theta.out_50_NDLM_synth_DISC
  expect_gt(out$repaired_slices_total, 0)
  expect_null(fixed$forecast_mean_draws_loglog1p)
  expect_true(fixed$prediction_cache_invalidated)
  expect_equal(fixed$forecast_gauge_loading, obj$forecast_gauge_loading)
  expect_gte(min(eigen(fixed$sC_ens[[1]][, , 1], symmetric = TRUE)$values), 1e-6)
})

test_that("unchanged export covariances preserve cached mean draws", {
  e <- audit_export_helpers()
  p <- tempfile(fileext = ".RData"); on.exit(unlink(p), add = TRUE)
  obj <- list(sC = array(diag(2), c(2, 2, 1)),
              sC_ens = list(array(diag(2), c(2, 2, 1))),
              forecast_mean_draws_loglog1p = matrix(1, 8, 1))
  saved <- new.env(parent = emptyenv())
  assign("new.theta.out_50_NDLM_synth_DISC", obj, saved)
  save(list = ls(saved), file = p, envir = saved)
  out <- e$ndlm_cov_harden_rdata(p, 1e-6, 1e5, 0)
  loaded <- new.env(parent = emptyenv()); load(p, loaded)
  expect_equal(out$repaired_slices_total, 0)
  expect_equal(loaded$new.theta.out_50_NDLM_synth_DISC$forecast_mean_draws_loglog1p,
               obj$forecast_mean_draws_loglog1p)
})
