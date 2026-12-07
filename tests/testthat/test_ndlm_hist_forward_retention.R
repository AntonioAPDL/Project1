# Keep this helper contract isolated from other tests' sourced model bindings.
g1_hist_env <- new.env(parent = globalenv())
for (file in c("00_constants.R", "02_model_spec.R", "03_vb_updates.R", "07_state_registry.R", "08_vb_cavi_exact.R")) {
  sys.source(testthat::test_path("..", "..", "R", "unified", "families", "ndlm_main", file), g1_hist_env)
}
sys.source(testthat::test_path("..", "..", "R", "model_audit", "gaussian_reference.R"), g1_hist_env)

g1_hist_args <- function(mode = "drop") {
  inputs <- g1_hist_env$model_audit_gaussian_inputs()
  constants <- g1_hist_env$model_audit_gaussian_constants(mode)
  list(inputs = inputs, registry = g1_hist_env$ndlm_exact_build_registry(inputs, constants),
       tau_by_source = c(usgs = 2, nws = 3, glofas = 5), constants = constants)
}

test_that("historical forward pass retains the complete public result by default", {
  for (mode in c("drop", "keep")) {
    args <- g1_hist_args(mode)
    full <- do.call(g1_hist_env$ndlm_exact_hist_forward_pass, args)
    explicit <- do.call(g1_hist_env$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = TRUE)))
    expect_identical(full, explicit)
    expect_identical(names(full), c("Q_hist", "filter_mean", "filter_cov", "terminal_mean", "terminal_cov", "loglik"))
    expect_identical(dim(full$filter_mean), as.integer(c(args$registry$hist_dim, args$inputs$T)))
    expect_identical(dim(full$filter_cov), as.integer(c(args$registry$hist_dim, args$registry$hist_dim, args$inputs$T)))
    expect_identical(full$terminal_mean, full$filter_mean[, args$inputs$T])
    expect_identical(full$terminal_cov, full$filter_cov[, , args$inputs$T])
  }
})

test_that("reduced historical retention preserves recursion outputs and RNG exactly", {
  withr::local_seed(20261206L)
  for (mode in c("drop", "keep")) {
    args <- g1_hist_args(mode)
    before <- .Random.seed
    full <- do.call(g1_hist_env$ndlm_exact_hist_forward_pass, args)
    expect_identical(.Random.seed, before)
    reduced <- do.call(g1_hist_env$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = FALSE)))
    expect_identical(.Random.seed, before)
    expect_identical(names(full), names(reduced))
    expect_null(reduced$filter_mean)
    expect_null(reduced$filter_cov)
    retained <- c("Q_hist", "terminal_mean", "terminal_cov", "loglik")
    expect_identical(full[retained], reduced[retained])
    expect_lt(as.numeric(object.size(reduced)), as.numeric(object.size(full)))
    expect_null(reduced$Q_hist[[1L]])
  }
})

test_that("reduced retention handles one step, missing sources and nondefault stabilization", {
  for (boundary in c("one_step", "missing_sources", "stabilization")) {
    args <- g1_hist_args()
    if (boundary == "one_step") {
      args$inputs$T <- 1L
      args$inputs$y <- args$inputs$y[1L]
      args$inputs$X <- args$inputs$X[1L, , drop = FALSE]
      args$inputs$retros <- lapply(args$inputs$retros, function(x) x[1L])
      args$registry <- g1_hist_env$ndlm_exact_build_registry(args$inputs, args$constants)
    } else if (boundary == "missing_sources") {
      args$inputs$retros$usgs[2L] <- NA_real_
      args$inputs$retros <- lapply(args$inputs$retros, function(x) { x[4L] <- NA_real_; x })
    } else {
      args$constants$stabilization$cov_eig_floor <- 0.05
      args$constants$stabilization$cov_eig_cap <- 20
      args$constants$stabilization$cov_diag_jitter <- 0.001
    }
    full <- do.call(g1_hist_env$ndlm_exact_hist_forward_pass, args)
    reduced <- do.call(g1_hist_env$ndlm_exact_hist_forward_pass, c(args, list(retain_intermediates = FALSE)))
    full["filter_mean"] <- list(NULL)
    full["filter_cov"] <- list(NULL)
    expect_identical(reduced, full, info = boundary)
  }
})

test_that("retention flag rejects ambiguous values before touching model inputs", {
  for (flag in list(NULL, logical(), NA, c(TRUE, FALSE), 1L, "TRUE")) {
    expect_error(g1_hist_env$ndlm_exact_hist_forward_pass(NULL, NULL, NULL, NULL, retain_intermediates = flag),
                 "one non-missing logical")
  }
})
