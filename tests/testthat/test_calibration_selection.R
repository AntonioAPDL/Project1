selection_repo <- normalizePath(testthat::test_path("..", ".."))
source(file.path(selection_repo, "R/calibration/compact_outputs.R"))
source(file.path(selection_repo, "R/calibration/selection.R"))

selection_fixture <- function(root, role = "calibration", failed = FALSE, mismatched_truth = FALSE) {
  input <- file.path(selection_repo, "tests/testthat/test_calibration_selection.R")
  rows <- list(); k <- 0L
  for (id in c("simple", "complex")) for (origin in c("2021-01-23", "2021-03-24")) {
    k <- k + 1L; run_id <- paste(id, origin, sep = "-")
    path <- file.path(root, run_id)
    meta <- list(run_id = run_id, origin = origin, role = role, variant = "N-M-T1",
      decision_time = paste0(origin, "T12:00:00Z"), source_revision = "fixture",
      effective_config = list(fixture = TRUE), seed = list(forecast = 1L),
      status = if (failed && k == 1L) "iteration_capped" else "converged",
      diagnostics_qualified = TRUE, iterations = 2L,
      representation_kind = "monte_carlo_marginals",
      source_refs = list(cco_file_ref(input)), input_refs = list(cco_file_ref(input)))
    cco_export(matrix(if (id == "simple") 1.1 else 1, 2, 28),
      as.character(as.Date(origin) + 1:28), meta, path,
      observed_raw = rep(if (id == "simple" && mismatched_truth) 1.1 else 1, 28),
      verification_refs = list(cco_file_ref(input)))
    rows[[k]] <- data.frame(candidate = id, origin = origin, variant = "N-M-T1",
      run_id = run_id, record_dir = path, complexity_rank = if (id == "simple") 1L else 2L)
  }
  do.call(rbind, rows)
}

testthat::test_that("lead groups receive explicit equal total weight", {
  scores <- data.frame(target_index = 1:28, wis_raw = c(rep(2, 8), rep(5, 20)))
  testthat::expect_equal(unname(calibration_objective(scores)), c(2, 5, 3.5))
  testthat::expect_equal(calibration_objective(scores, .25)[[3]], 4.25)
  testthat::expect_error(calibration_objective(scores[-1, ]), "28-target")
})

testthat::test_that("paired ranking uses declared tolerances and complexity order", {
  index <- selection_fixture(withr::local_tempdir())
  origins <- c("2021-01-23", "2021-03-24")
  a <- calibration_rank_records(index, origins, "converged", .2, .01)
  b <- calibration_rank_records(index, origins, "converged", 0, 0)
  testthat::expect_identical(a$winner, "simple")
  testthat::expect_identical(b$winner, "complex")
  testthat::expect_false(a$assessment_read)
  testthat::expect_error(calibration_rank_records(index[-1, ], origins, "converged", 0, 0), "same declared")
  testthat::expect_error(calibration_rank_records(rbind(index, index[1, ]), origins,
    "converged", 0, 0), "Duplicate")
})

testthat::test_that("failed origins cannot be silently dropped and assessment cannot select", {
  index <- selection_fixture(withr::local_tempdir(), failed = TRUE)
  origins <- c("2021-01-23", "2021-03-24")
  out <- calibration_rank_records(index, origins, "converged", 1, 0)
  testthat::expect_identical(out$winner, "complex")
  testthat::expect_false(out$summary$eligible[out$summary$candidate == "simple"])
  testthat::expect_true(is.na(out$summary$objective[out$summary$candidate == "simple"]))
  bad <- selection_fixture(withr::local_tempdir(), role = "assessment")
  testthat::expect_error(calibration_rank_records(bad, origins, "converged", 0, 0), "role")
  testthat::expect_error(calibration_rank_records(index, origins, "iteration_capped", 0, 0), "capped")
  bad_truth <- selection_fixture(withr::local_tempdir(), mismatched_truth = TRUE)
  testthat::expect_error(calibration_rank_records(bad_truth, origins, "converged", 0, 0),
    "identical verification")
})
