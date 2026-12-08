source(testthat::test_path("..", "..", "R/calibration/shared_inputs_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_product_forecasts_v2.R"))

product_fixture_v2 <- function() {
  origin <- as.Date("1993-01-05")
  history <- data.frame(date = as.character(origin - 4:0), ppt_mm = as.numeric(1:5),
    soil_m3_m3 = .1 + (1:5) / 100, gauge_cms = as.numeric(1:5),
    nwm_cms = as.numeric(2:6), glofas_cms = as.numeric(3:7),
    gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  history$gauge_cms[5L] <- NA_real_; history$gauge_observed[5L] <- FALSE
  weather <- expand.grid(member = 0:30, forecast_day = 1:28)
  target <- origin + weather$forecast_day
  weather$study_origin <- as.character(origin)
  weather$weather_issue_date <- as.character(origin - 1)
  weather$weather_cycle_hour_utc <- 0L
  weather$target_date <- as.character(target)
  weather$precip_mm <- weather$member / 100 + weather$forecast_day
  weather$soil_m3_m3 <- .2 + weather$member / 1000
  weather$interval_start_utc <- paste0(target, "T00:00:00Z")
  weather$interval_end_utc <- paste0(target + 1, "T00:00:00Z")
  weather$native_precip_intervals <- weather$native_soil_samples <- 4L
  weather$first_native_endpoint_hours <- 24L * (weather$forecast_day + 1L) + 6L
  weather$last_native_endpoint_hours <- 24L * (weather$forecast_day + 2L)
  weather$soil_daily_statistic <- "six_hour_right_endpoint_mean"
  weather$time_contract <- "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h"
  prepared <- shared_inputs_prepare_v2(history, weather, as.character(origin))
  members <- function(days, numbers) {
    out <- data.frame(target_date = as.character(origin + seq_len(days)))
    for (m in numbers) out[[sprintf("member_%02d", m)]] <- seq_len(days) * (m + 1)^2
    out
  }
  list(prepared = prepared, nwm = members(8L, 1:7), glofas = members(28L, 0:50))
}

testthat::test_that("physical ensembles have exact horizons and separate transformation conventions", {
  f <- product_fixture_v2()
  out <- shared_inputs_attach_products_v2(f$prepared, f$nwm, f$glofas)
  testthat::expect_equal(dim(out$products$nwm$physical_members_cms), c(8L, 7L))
  testthat::expect_equal(dim(out$products$glofas$physical_members_cms), c(28L, 51L))
  testthat::expect_equal(unname(out$products$nwm$physical_member_mean_cms[1L]), sum((2:8)^2) / 7)
  testthat::expect_equal(unname(out$products$nwm$log1p_member_mean[1L]), sum(log1p((2:8)^2)) / 7)
  testthat::expect_gt(log1p(out$products$nwm$physical_member_mean_cms[1L]) -
    out$products$nwm$log1p_member_mean[1L], .01)
  testthat::expect_identical(out$scales$discharge_mean_order,
    "log1p_each_issued_member_then_arithmetic_mean")
  testthat::expect_identical(out$scales$weather_mean_order, "physical_daily_member_then_all31_mean")
})

testthat::test_that("NWM day nine absence and unknown gauge remain structural NA", {
  f <- product_fixture_v2(); out <- shared_inputs_attach_products_v2(f$prepared, f$nwm, f$glofas)
  testthat::expect_equal(dim(out$log1p_members_padded$nwm), c(28L, 7L))
  testthat::expect_true(all(is.finite(out$log1p_members_padded$nwm[1:8, ])))
  testthat::expect_true(all(is.na(out$log1p_members_padded$nwm[9:28, ])))
  testthat::expect_true(all(is.na(out$log1p_channel_member_means[, "gauge"])))
  testthat::expect_false(any(out$product_available[, "gauge"]))
  testthat::expect_true(all(out$product_available[1:8, "nwm"]))
  testthat::expect_false(any(out$product_available[9:28, "nwm"]))
  testthat::expect_true(all(out$product_available[, "glofas"]))
})

testthat::test_that("all routes share features and masks without implying inference or member independence", {
  f <- product_fixture_v2(); before <- serialize(f$prepared, NULL)
  out <- shared_inputs_attach_products_v2(f$prepared, f$nwm, f$glofas)
  testthat::expect_identical(serialize(f$prepared, NULL), before)
  testthat::expect_identical(out$common, f$prepared)
  testthat::expect_length(out$routes, 9L)
  for (route in out$routes) {
    testthat::expect_identical(route$feature_identity_sha256, out$feature_identity_sha256)
    testthat::expect_false(route$fit_inputs_ready)
    testthat::expect_false(route$fitting_authorized)
    testthat::expect_false(route$likelihood_mask_support_qualified)
    testthat::expect_false(route$product_forecast_likelihood_qualified)
    testthat::expect_identical(route$issued_product_sources,
      if (grepl("-U-T1$", route$variant)) character() else c("nwm", "glofas"))
  }
  testthat::expect_false(any(unlist(out$scientific_qualification)))
  testthat::expect_false(out$products$nwm$conditional_independence_or_likelihood_weight_selected)
  testthat::expect_false(out$products$glofas$conditional_independence_or_likelihood_weight_selected)
})

testthat::test_that("member column ordering is canonical while physical-value changes alter identity", {
  f <- product_fixture_v2(); a <- shared_inputs_attach_products_v2(f$prepared, f$nwm, f$glofas)
  b <- shared_inputs_attach_products_v2(f$prepared, f$nwm[rev(names(f$nwm))], f$glofas[rev(names(f$glofas))])
  testthat::expect_identical(a$physical_array_identity_sha256, b$physical_array_identity_sha256)
  testthat::expect_identical(a$products, b$products)
  f$nwm$member_01[1L] <- f$nwm$member_01[1L] + 1
  c <- shared_inputs_attach_products_v2(f$prepared, f$nwm, f$glofas)
  testthat::expect_false(identical(a$physical_array_identity_sha256, c$physical_array_identity_sha256))
  testthat::expect_identical(a$feature_identity_sha256, c$feature_identity_sha256)
})

testthat::test_that("missing members, wrong horizons and extra verification fields are refused", {
  f <- product_fixture_v2()
  for (source in c("nwm", "glofas")) {
    original <- f[[source]]
    bad <- list(original[-1L, ], original[rev(seq_len(nrow(original))), ], original[, -2L])
    extra <- original; extra$verification_gauge <- 1; bad[[length(bad) + 1L]] <- extra
    duplicate <- original; names(duplicate)[2L] <- names(duplicate)[3L]; bad[[length(bad) + 1L]] <- duplicate
    for (frame in bad) testthat::expect_error(shared_product_members_v2(frame,
      as.Date(f$prepared$origin), source))
  }
})

testthat::test_that("invalid physical member values are refused without filling", {
  f <- product_fixture_v2()
  for (value in list(NA_real_, NaN, Inf, -1)) {
    bad <- f$nwm; bad$member_01[1L] <- value
    testthat::expect_error(shared_inputs_attach_products_v2(f$prepared, bad, f$glofas), "finite nonnegative")
  }
  f$nwm$member_01 <- as.character(f$nwm$member_01)
  testthat::expect_error(shared_inputs_attach_products_v2(f$prepared, f$nwm, f$glofas), "numeric")
})

testthat::test_that("inconsistent origins or readiness promotions cannot enter this boundary", {
  f <- product_fixture_v2()
  for (field in c("fit_inputs_ready", "fitting_authorized", "likelihood_mask_support_qualified")) {
    bad <- f$prepared; bad[[field]] <- TRUE
    testthat::expect_error(shared_inputs_attach_products_v2(bad, f$nwm, f$glofas), "unqualified")
  }
  bad <- f$prepared; bad$calendar$forecast_dates[28L] <- "1993-02-03"
  testthat::expect_error(shared_inputs_attach_products_v2(bad, f$nwm, f$glofas), "calendar")
})
