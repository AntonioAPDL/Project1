source(testthat::test_path("..", "..", "R", "model_audit", "all_model_gaussian_benchmark.R"))

test_that("Gaussian evidence uses the closed common schema and a fixed required case set", {
  spec <- list(model = "N-U-T1", mode = "capture", backend = "r", repeats = 1L)
  doc <- agb_evidence_document(list(list(id = "gaussian.guard", status = "pass", scope = spec$model)), character(), spec)
  expect_setequal(names(doc), c("schema_version", "kind", "rows", "metadata"))
  expect_identical(doc$schema_version, 1L)
  expect_identical(doc$metadata$warnings, list())
  expect_identical(doc$metadata$full_data, FALSE)
  expect_length(agb_required_case_ids(1L), 8L)
  expect_length(agb_required_case_ids(3L), 14L)
  expect_false(anyDuplicated(agb_required_case_ids(7L)) > 0L)
})

test_that("Gaussian benchmark CLI refuses broader or ambiguous workloads", {
  root <- normalizePath(testthat::test_path("..", ".."))
  argv <- c(root, tempfile(), root, "drop", "capture", "r", "3")
  spec <- agb_parse_args(argv)
  expect_identical(spec$model, "N-M-T0")
  expect_identical(spec$draws, 64L)
  expect_identical(spec$sweeps, 3L)
  expect_identical(spec$repeats, 1L)
  expect_error(agb_parse_args(replace(argv, 7L, "3.2")), "integer")
  expect_error(agb_parse_args(replace(argv, 7L, "500")), "integer")
  expect_error(agb_parse_args(replace(argv, 4L, "full")), "Unsupported")
  expect_error(agb_parse_args(replace(argv, 6L, "automatic")), "Unsupported")
  expect_error(agb_parse_args(c(argv, "2")), "one repeat")
  expect_identical(agb_parse_args(c(replace(argv, 5L, "timing"), "5"))$repeats, 5L)
})

test_that("Gaussian environment explicitly separates fixed fixture work from production settings", {
  spec <- list(fixture = "/synthetic", route = "keep", backend = "r", sweeps = 4L, draws = 64L)
  env <- agb_environment(spec, "2010-02-17", "/external/fresh")
  expect_false(anyDuplicated(names(env)) > 0L)
  expect_identical(env[["NDLM_GAMSIG_MAX_ITER"]], "4")
  expect_identical(env[["NDLM_GAMSIG_MIN_TOTAL_ITERS"]], "4")
  expect_identical(env[["NDLM_POSTERIOR_DRAWS"]], "64")
  expect_identical(env[["NDLM_UNIV_POSTERIOR_DRAWS"]], "64")
  expect_identical(env[["NDLM_KALMAN_BACKEND"]], "r")
  expect_identical(env[["NDLM_FORECAST_TRANSFER_MODE"]], "keep")
  expect_identical(env[["NDLM_FORECAST_IW_EPSILON0"]], "48")
  expect_identical(env[["NDLM_RETROS_CSV"]], "/synthetic/retros.csv")
  expect_identical(env[["UNIFIED_COVARIATE_FEATURES_CSV"]], "/synthetic/features.csv")
  expect_identical(env[["DISC_USE_PREV"]], "FALSE")
})

test_that("native loader adaptation changes only the explicit sourceCpp head", {
  original <- quote({
    if (exists("owned", mode = "function")) return(invisible(TRUE))
    source <- "pinned.cpp"
    Rcpp::sourceCpp(source)
    invisible(TRUE)
  })
  adapted <- agb_replace_cpp_call(original)
  expect_identical(adapted$substitutions, 1L)
  expect_identical(adapted$body[[2L]], original[[2L]])
  expect_identical(adapted$body[[3L]], original[[3L]])
  expect_identical(adapted$body[[4L]], quote(.agb_source_cpp(source)))
  expect_identical(adapted$body[[5L]], original[[5L]])
  expect_error(agb_replace_cpp_call(quote({ 1 + 2 })), "exactly one")
  expect_error(agb_replace_cpp_call(quote({ Rcpp::sourceCpp(a); Rcpp::sourceCpp(b) })), "exactly one")
})

test_that("scientific mode comparison excludes only declared path provenance", {
  fit <- list(progress_log_path = "/one/log", seq_sigma = matrix(1:4, 2),
    seq_elbo = c(1, 2), new_theta = list(sm = matrix(0, 2, 3)), converged = FALSE)
  inputs <- list(input_paths = list(retros = "/one/retros"), y = c(1, 2), X = matrix(1, 2, 1))
  first <- agb_scientific_payload(fit, list(n_draws = 64L), inputs, list(G = diag(2)), list(state = 1:4))
  fit$progress_log_path <- "/two/log"; inputs$input_paths$retros <- "/two/retros"
  expect_identical(first, agb_scientific_payload(fit, list(n_draws = 64L), inputs, list(G = diag(2)), list(state = 1:4)))
  fit$seq_elbo[2L] <- 3
  expect_false(identical(first, agb_scientific_payload(fit, list(n_draws = 64L), inputs, list(G = diag(2)), list(state = 1:4))))
})
