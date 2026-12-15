vroot <- normalizePath(testthat::test_path("..", ".."))
source(file.path(vroot, "R/calibration/compact_outputs.R"))
source(file.path(vroot, "R/calibration/verification_scores.R"))

verification_fixture <- function() {
  root <- tempfile("verification-check-"); dir.create(root)
  source <- file.path(root, "source.txt"); writeLines("fixed fixture input", source)
  origin <- "2021-01-23"; dates <- as.character(as.Date(origin) + 1:28)
  values <- matrix((1:112)/13, 4, 28)
  observations <- data.frame(target_date = dates, observed_raw = (1:28)/5,
    eligible = TRUE, exclusion_reason = "", stringsAsFactors = FALSE)
  metadata <- list(run_id = "fixture", origin = origin, role = "fixture", variant = "N-U-T1",
    decision_time = paste0(origin, "T23:59:00Z"), source_revision = "synthetic_test",
    effective_config = list(fixture = TRUE), seed = list(forecast = 1L),
    status = "fixture", iterations = 1L, representation_kind = "monte_carlo_marginals",
    source_refs = list(cco_file_ref(source)), input_refs = list(cco_file_ref(source)))
  compact <- file.path(root, "forecast")
  cco_export(values, dates, metadata, compact)
  list(root = root, source = source, observations = observations, values = values,
    compact = compact, refs = list(cco_file_ref(source)))
}

testthat::test_that("finite verification agrees with old scoring without modifying forecasts", {
  f <- verification_fixture()
  before <- cco_sha256(file.path(f$compact, "forecast.rds"))
  x <- calibration_verification_score(f$compact, f$observations, f$refs)
  expected <- cco_score(f$values, f$observations$observed_raw)
  testthat::expect_identical(x$scores$per_target$crps_ecdf_raw, expected$per_target$crps_ecdf_raw)
  testthat::expect_identical(x$scores$per_target$wis_raw, expected$per_target$wis_raw)
  testthat::expect_identical(x$eligible_case_count, 28L)
  testthat::expect_identical(cco_sha256(file.path(f$compact, "forecast.rds")), before)
  testthat::expect_false(x$selection_performed)
})

testthat::test_that("excluded targets preserve leads and use exact common denominators", {
  f <- verification_fixture(); f$observations$observed_raw[c(3,12)] <- NA_real_
  f$observations$eligible[c(3,12)] <- FALSE
  f$observations$exclusion_reason[c(3,12)] <- c("missing", "quality_excluded")
  a <- calibration_verification_score(f$compact, f$observations, f$refs, 1:8)
  b <- calibration_verification_score(f$compact, f$observations, f$refs, 1:28)
  testthat::expect_identical(a$eligible_case_count, 7L)
  testthat::expect_identical(b$eligible_case_count, 26L)
  testthat::expect_identical(b$scores$per_target$target_index, setdiff(1:28, c(3L,12L)))
  testthat::expect_identical(b$scores$per_target$target_date, f$observations$target_date[f$observations$eligible])
  testthat::expect_equal(nrow(b$scores$quantile_coverage), 26L*7L)
  testthat::expect_equal(nrow(b$scores$intervals), 26L*3L)
  testthat::expect_false(b$excluded_cases_imputed)
  testthat::expect_false(b$forecast_leads_removed)
  k <- 4L; v <- f$values[, k]; y <- f$observations$observed_raw[k]
  independent <- mean(abs(v-y))-.5*mean(abs(outer(v,v,"-")))
  testthat::expect_equal(b$scores$per_target$crps_ecdf_raw[b$scores$per_target$target_index == k], independent)
  testthat::expect_equal(b$cases$eligible, f$observations$eligible)
})

testthat::test_that("empty eligibility is explicit and creates no zero score", {
  f <- verification_fixture(); f$observations$observed_raw[] <- NA_real_
  f$observations$eligible[] <- FALSE; f$observations$exclusion_reason[] <- "missing"
  x <- calibration_verification_score(f$compact, f$observations, f$refs)
  testthat::expect_identical(x$status, "NO_ELIGIBLE_CASES")
  testthat::expect_identical(x$eligible_case_count, 0L)
  testthat::expect_null(x$scores)
})

testthat::test_that("ambiguous masks, calendars and selected lead sets are rejected", {
  f <- verification_fixture()
  for (value in c(Inf, -Inf, NaN, NA_real_)) {
    x <- f$observations; x$observed_raw[3] <- value
    testthat::expect_error(calibration_verification_score(f$compact, x, f$refs), "Verification|verification")
  }
  x <- f$observations; x$eligible[3] <- FALSE
  testthat::expect_error(calibration_verification_score(f$compact, x, f$refs), "excluded")
  x$observed_raw[3] <- NA_real_
  testthat::expect_error(calibration_verification_score(f$compact, x, f$refs), "excluded")
  x <- f$observations; x$target_date <- rev(x$target_date)
  testthat::expect_error(calibration_verification_score(f$compact, x, f$refs), "calendar")
  for (leads in list(c(1L,1L), c(2L,1L), 0L, 29L, .5, numeric()))
    testthat::expect_error(calibration_verification_score(f$compact, f$observations, f$refs, leads), "Leads")
})

testthat::test_that("sidecars read exactly and resist corruption or changed case definitions", {
  f <- verification_fixture(); out <- file.path(f$root, "scores")
  a <- calibration_export_verification(f$compact, f$observations, f$refs, out)
  testthat::expect_identical(calibration_read_verification(out, f$compact), a)
  testthat::expect_error(calibration_export_verification(f$compact, f$observations, f$refs, out), "new")
  b <- calibration_verification_score(f$compact, f$observations, f$refs, 1:8)
  testthat::expect_false(identical(a$verification_case_sha256, b$verification_case_sha256))
  writeLines("corrupted", file.path(out, "verification.rds"))
  testthat::expect_error(calibration_read_verification(out, f$compact), "hash mismatch")
})

testthat::test_that("eight-day and 28-day methods share the same eight-day case identity", {
  f <- verification_fixture()
  metadata <- cco_read(f$compact)$record$metadata
  metadata$run_id <- "eight_day_baseline"; metadata$variant <- "NWM-raw"
  metadata$representation_kind <- "empirical_ensemble"
  compact8 <- file.path(f$root, "forecast8")
  cco_export(f$values[,1:8], f$observations$target_date[1:8], metadata, compact8)
  short <- calibration_verification_score(compact8, f$observations[1:8,], f$refs)
  long <- calibration_verification_score(f$compact, f$observations, f$refs, 1:8)
  testthat::expect_identical(short$verification_case_sha256, long$verification_case_sha256)
  testthat::expect_identical(short$scores$per_target, long$scores$per_target)
})
