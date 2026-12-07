source(testthat::test_path("..", "..", "scripts", "run_gaussian_g1_components.R"))

test_that("G1 component CLI fixes the bounded history and repetition protocol", {
  root <- normalizePath(testthat::test_path("..", ".."))
  spec <- g1_parse(c(root, tempfile(), root))
  expect_identical(spec$sizes, c(48L, 128L, 512L))
  expect_identical(spec$pairs, 5L)
  expect_error(g1_parse(c(root, tempfile())), "Usage")
  expect_error(g1_make_fixture(tempfile(), 13000L), "128/512")
})

test_that("G1 retention comparison detects scientific or RNG mutation", {
  full <- list(Q_hist = list(NULL, diag(2)), filter_mean = matrix(as.numeric(1:6), 2),
    filter_cov = array(1, c(2, 2, 3)), terminal_mean = c(1, 2), terminal_cov = diag(2), loglik = -3)
  # A reduced API must retain the two field names explicitly, with NULL values.
  reduced <- full; reduced["filter_mean"] <- list(NULL); reduced["filter_cov"] <- list(NULL)
  check <- g1_compare(full, reduced, 1:4, 1:4, 1:4)
  expect_true(check$pass)
  expect_lt(check$reduced_return_bytes, check$full_return_bytes)
  expect_equal(check$theoretical_numeric_array_bytes, 8 * (6 + 12))
  changed <- reduced; changed$loglik <- -4
  expect_false(g1_compare(full, changed, 1:4, 1:4, 1:4)$pass)
  expect_false(g1_compare(full, reduced, 1:4, 1:4, 2:5)$pass)
})

test_that("G1 timing protocol refuses unplanned repetition expansion", {
  expect_error(g1_pair_times(function(...) NULL, list(), pairs = 50L), "five paired")
  expect_error(g1_pair_times(function(...) NULL, list(), pairs = 5.5), "five paired")
})

test_that("G1 derived CSV expansion passes the independent synthetic recipe guard", {
  skip_if_not_installed("digest"); skip_if_not_installed("jsonlite")
  td <- withr::local_tempdir()
  fixture <- g1_make_fixture(file.path(td, "derived_128"), 128L)
  e <- new.env(parent = globalenv())
  sys.source(testthat::test_path("..", "..", "R", "model_audit", "all_model_optimization_guards.R"), e)
  names <- c("retros.csv", "nws.csv", "glofas.csv", "features.csv")
  guarded <- e$amo_guard_inputs(file.path(fixture, "fixture_manifest.json"),
    stats::setNames(file.path(fixture, names), names), 128L, "2010-01-01", "2010-05-08",
    file.path(td, "fresh_component_output"), "N-M-T0",
    repo_root = normalizePath(testthat::test_path("..", "..")))
  expect_identical(guarded$status, "pass")
  expect_identical(guarded$history_rows, 128L)
  expect_identical(guarded$full_data_execution_permitted, FALSE)
  expect_false(dir.exists(file.path(td, "fresh_component_output")))
})
