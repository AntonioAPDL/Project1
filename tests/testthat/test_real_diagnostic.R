library(testthat)
source(file.path(normalizePath(testthat::test_path("..", "..")), "R/calibration/real_diagnostic.R"))

campaign_fixture <- function() list(kind="approved_bounded_real_diagnostic_v1",
  diagnostic_only_archive_use_approved=TRUE, structured_exact_candidate_approved=TRUE,
  source_adopted=FALSE, calibration_agreed=FALSE, reference_replacement=FALSE,
  full_history_fitting=FALSE, history_start="2010-01-01", origin="2021-01-23",
  history_rows=4041, max_iter=150, n_draws=256, feature_recipe="ppt_soil",
  lambda=.97, discount=.9999, c=1, epsilon=365)

test_that("explicit diagnostic permission does not adopt sources or calibration", {
  x <- campaign_fixture(); expect_silent(qd_validate_campaign(x))
  for (key in c("source_adopted","calibration_agreed","reference_replacement","full_history_fitting")) {
    changed <- x; changed[[key]] <- TRUE
    expect_error(qd_validate_campaign(changed), "Unsupported diagnostic scope")
  }
  for (key in c("diagnostic_only_archive_use_approved","structured_exact_candidate_approved")) {
    changed <- x; changed[[key]] <- FALSE
    expect_error(qd_validate_campaign(changed), "Explicit diagnostic approvals")
  }
})
test_that("the diagnostic approval cannot silently expand dates, controls or effort", {
  x <- campaign_fixture()
  for (pair in list(list("history_start","1993-01-01"),list("origin","2022-12-25"),
    list("max_iter",1000),list("n_draws",2000),list("history_rows",48),list("lambda",.99))) {
    changed <- x; changed[[pair[[1]]]] <- pair[[2]]
    expect_error(qd_validate_campaign(changed))
  }
})
test_that("actual diagnostic evidence cannot be changed after binding", {
  path <- tempfile(); writeLines("actual bounded input", path); ref <- qd_ref(path)
  expect_identical(qd_checked(ref), normalizePath(path))
  writeLines("changed", path); expect_error(qd_checked(ref), "Diagnostic reference changed")
})
