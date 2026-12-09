shared_mapping_root <- normalizePath(testthat::test_path("..", ".."))
for (file in c("R/calibration/shared_inputs_v2.R", "R/calibration/shared_product_forecasts_v2.R",
               "R/calibration/shared_model_inputs.R", "R/model_audit/shared_consumer_fixture.R"))
  source(file.path(shared_mapping_root, file))
mapping_settings <- list(enabled = TRUE, feature_names = c("PPT", "SOIL"),
  prior_variance = .7, discount = .9999)
mapping_prepare <- function(f, variant = "N-M-T1")
  shared_model_inputs(f$view, f$products, variant, mapping_settings, shared_mapping_root)

testthat::test_that("all nine variants share actual named physical designs", {
  f <- shared_model_fixture(); original <- serialize(f, NULL)
  for (variant in names(f$view$routes)) {
    x <- mapping_prepare(f, variant)
    testthat::expect_identical(x$X, f$view$features$X_history)
    testthat::expect_identical(x$X_future, f$view$features$X_future)
    testthat::expect_identical(x$X_direct_hist, x$X)
    testthat::expect_equal(x$retros$nws, log1p(f$history$nwm_cms))
    testthat::expect_equal(x$retros$glofas, log1p(f$history$glofas_cms))
    multi <- !grepl("-U-T1$", variant)
    testthat::expect_identical(rownames(x$legacy_frame$Y),
      if (multi) c("USGS", "GloFAS", "NWS3.0") else "USGS")
    testthat::expect_equal(unname(x$legacy_frame$Y[1L, ]), x$y)
    if (multi) {
      testthat::expect_equal(unname(x$legacy_frame$Y[2L, ]), x$retros$glofas)
      testthat::expect_equal(unname(x$legacy_frame$Y[3L, ]), x$retros$nws)
    }
    testthat::expect_false(x$binding$production_fitting_authorized)
    testthat::expect_false(x$binding$source_editions_qualified)
    testthat::expect_false(x$binding$historical_availability_qualified)
  }
  testthat::expect_identical(serialize(f, NULL), original)
})

testthat::test_that("named source permutation preserves every mapped value and identity", {
  f <- shared_model_fixture(missing = TRUE); a <- mapping_prepare(f)
  for (key in names(f$view$observations))
    f$view$observations[[key]] <- f$view$observations[[key]][, c("glofas", "gauge", "nwm"), drop = FALSE]
  f$products$common <- f$view
  testthat::expect_identical(mapping_prepare(f), a)
})

testthat::test_that("masks remain source specific while all calendar states are retained", {
  f <- shared_model_fixture(missing = TRUE); x <- mapping_prepare(f)
  testthat::expect_identical(x$T, 48L)
  testthat::expect_identical(as.character(x$dates_hist), f$history$date)
  testthat::expect_true(all(!x$observed_mask[9L, ]))
  testthat::expect_true(all(is.na(x$legacy_frame$Y[, 9L])))
  testthat::expect_equal(unname(colSums(x$observed_mask)), c(44L, 45L, 46L))
  testthat::expect_identical(unname(x$legacy_frame$observed_mask[3L, ]), f$history$nwm_observed)
  testthat::expect_true(all(is.na(tail(x$y, 2L))))
})

testthat::test_that("product transformations and structural horizons remain exact", {
  f <- shared_model_fixture(); x <- mapping_prepare(f)
  testthat::expect_identical(x$forecast$nws, as.numeric(rowMeans(log1p(as.matrix(f$nwm_members[-1L])))))
  testthat::expect_identical(x$forecast$glofas, as.numeric(rowMeans(log1p(as.matrix(f$glofas_members[-1L])))))
  testthat::expect_gt(max(abs(x$forecast$glofas - log1p(rowMeans(as.matrix(f$glofas_members[-1L]))))), 1e-6)
  testthat::expect_true(all(is.na(x$forecast$nws_members[9:28, ])))
  testthat::expect_true(all(is.finite(x$forecast$nws_members[1:8, ])))
  testthat::expect_identical(x$legacy_frame$ranges, c(28L, 8L))
  testthat::expect_identical(x$legacy_frame$ensembles[[1]], x$forecast$glofas_members)
  testthat::expect_identical(x$legacy_frame$ensembles[[2]], x$forecast$nws_members[1:8, ])
})

for (bad in c("mask", "transform", "physical", "feature", "products", "padding", "names", "view")) local({
  issue <- bad
  testthat::test_that(paste("changed shared inputs are refused:", issue), {
    f <- shared_model_fixture()
    if (issue == "mask") f$view$observations$observed[1, 1] <- FALSE
    if (issue == "transform") f$view$observations$log1p_cms[1, 2] <- 90
    if (issue == "physical") f$view$physical$history$gauge_cms[1] <- 200
    if (issue == "feature") f$view$features$X_history[1, 1] <- 200
    if (issue == "products") f$products$products$nwm$physical_members_cms[1, 1] <- 200
    if (issue == "padding") f$products$log1p_members_padded$nwm[9, 1] <- 200
    if (issue == "names") colnames(f$view$observations$raw_cms) <- c("gauge", "gauge", "glofas")
    if (issue != "view") f$products$common <- f$view
    else f$products$common$origin <- "2021-01-24"
    testthat::expect_error(mapping_prepare(f))
  })
})

testthat::test_that("mapping chooses no controls, consumes no RNG and opens no verification", {
  f <- shared_model_fixture(); set.seed(98); before <- .Random.seed
  old <- Sys.getenv("DIRECT_REGRESSION_DISCOUNT", unset = NA_character_)
  Sys.setenv(DIRECT_REGRESSION_DISCOUNT = ".1")
  on.exit(if (is.na(old)) Sys.unsetenv("DIRECT_REGRESSION_DISCOUNT") else Sys.setenv(DIRECT_REGRESSION_DISCOUNT = old))
  x <- mapping_prepare(f)
  testthat::expect_identical(.Random.seed, before)
  testthat::expect_identical(x$direct_regression$discount, .9999)
  testthat::expect_identical(Sys.getenv("DIRECT_REGRESSION_DISCOUNT"), ".1")
  testthat::expect_false("verification" %in% names(x))
  testthat::expect_error(shared_model_inputs(f$view, f$products, "unknown", mapping_settings,
    shared_mapping_root), "Unknown")
  invalid <- mapping_settings; invalid$feature_names <- "absent"
  testthat::expect_error(shared_model_inputs(f$view, f$products, "N-U-T1", invalid,
    shared_mapping_root), "available")
  incomplete <- mapping_settings; incomplete$discount <- NULL
  testthat::expect_error(shared_model_inputs(f$view, f$products, "N-U-T1", incomplete,
    shared_mapping_root), "explicitly")
})
