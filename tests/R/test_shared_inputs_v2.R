source(testthat::test_path("..", "..", "R", "calibration", "shared_inputs_v2.R"))

shared_v2_fixture <- function(start = "1993-01-01", days = 5L) {
  dates <- as.Date(start) + seq_len(days) - 1L
  origin <- as.character(tail(dates, 1L))
  history <- data.frame(date = as.character(dates), ppt_mm = as.numeric(seq_len(days)),
    soil_m3_m3 = rep(.3, days), gauge_cms = as.numeric(seq_len(days)),
    nwm_cms = as.numeric(seq_len(days) + 1), glofas_cms = as.numeric(seq_len(days) + 2),
    gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  members <- do.call(rbind, lapply(1:28, function(day) data.frame(
    study_origin = origin, weather_issue_date = as.character(as.Date(origin) - 1), weather_cycle_hour_utc = 0L,
    target_date = as.character(as.Date(origin) + day), forecast_day = day, member = 0:30,
    precip_mm = as.numeric(day + (0:30)^2), soil_m3_m3 = .2 + (0:30) / 1000,
    interval_start_utc = paste0(as.Date(origin) + day, "T00:00:00Z"),
    interval_end_utc = paste0(as.Date(origin) + day + 1, "T00:00:00Z"),
    native_precip_intervals = 4L, native_soil_samples = 4L,
    first_native_endpoint_hours = 24L * (day + 1L) + 6L, last_native_endpoint_hours = 24L * (day + 2L),
    soil_daily_statistic = "six_hour_right_endpoint_mean",
    time_contract = "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h")))
  list(history = history, members = members, origin = origin)
}

shared_v2_prepare <- function(fixture, ...) shared_inputs_prepare_v2(
  fixture$history, fixture$members, fixture$origin, synthetic_fixture = TRUE, ...)

testthat::test_that("complete calendar and prior-cycle means are prepared without fitting readiness", {
  x <- shared_v2_fixture()
  out <- shared_v2_prepare(x, scaling = "none")
  testthat::expect_identical(out$schema_version, 2L)
  testthat::expect_identical(out$calendar$state_dates, x$history$date)
  testthat::expect_equal(out$physical$forecast_weather_means$ppt_mm,
    vapply(1:28, function(day) sum(day + (0:30)^2) / 31, 0))
  testthat::expect_equal(out$physical$forecast_weather_means$soil_m3_m3, rep(.215, 28))
  testthat::expect_equal(unname(out$observations$log1p_cms[, "gauge"]), log1p(x$history$gauge_cms))
  for (value in c(list(out), out$routes)) {
    testthat::expect_true(value$preparation_only)
    testthat::expect_false(value$fit_inputs_ready)
    testthat::expect_false(value$fitting_authorized)
    testthat::expect_false(value$likelihood_mask_support_qualified)
  }
  testthat::expect_false(out$source_contract$numerical_editions_qualified)
  testthat::expect_false(out$source_contract$publication_availability_qualified)
  testthat::expect_false(out$source_contract$model_drivers_integrated)
})

testthat::test_that("missing gauge preserves every daily state and separate source endpoints", {
  x <- shared_v2_fixture()
  x$history$gauge_cms[4:5] <- NA_real_
  x$history$gauge_observed[4:5] <- FALSE
  out <- shared_v2_prepare(x)
  testthat::expect_identical(out$calendar$state_endpoint, x$origin)
  testthat::expect_identical(out$calendar$last_observed_dates_within_view$gauge, "1993-01-03")
  testthat::expect_identical(out$calendar$last_observed_dates_within_view$nwm, x$origin)
  testthat::expect_equal(nrow(out$features$X_history), 5)
  testthat::expect_true(all(is.na(out$observations$log1p_cms[4:5, "gauge"])))
  testthat::expect_equal(out$routes[["N-U-T1"]]$observed_counts$gauge, 3)
})

testthat::test_that("one missing product and an all-source gap remain source-specific masks", {
  x <- shared_v2_fixture()
  x$history$nwm_cms[2:3] <- NA_real_; x$history$nwm_observed[2:3] <- FALSE
  for (source in c("gauge", "nwm", "glofas")) {
    x$history[[paste0(source, "_cms")]][4] <- NA_real_
    x$history[[paste0(source, "_observed")]][4] <- FALSE
  }
  out <- shared_v2_prepare(x)
  testthat::expect_identical(unname(out$observations$observed[4, ]), c(FALSE, FALSE, FALSE))
  testthat::expect_true(out$observations$observed[2, "gauge"])
  testthat::expect_false(out$observations$observed[2, "nwm"])
  testthat::expect_equal(out$calendar$historical_observation_counts$nwm, 2)
  testthat::expect_equal(nrow(out$features$X_history), 5)
})

testthat::test_that("an entirely unobserved source has no invented endpoint", {
  x <- shared_v2_fixture()
  x$history$gauge_cms[] <- NA_real_; x$history$gauge_observed[] <- FALSE
  out <- shared_v2_prepare(x)
  testthat::expect_true(is.na(out$calendar$last_observed_dates_within_view$gauge))
  testthat::expect_equal(out$calendar$historical_observation_counts$gauge, 0)
  testthat::expect_true(all(is.na(out$observations$raw_cms[, "gauge"])))
})

testthat::test_that("all nine routes reference the same designs and declared consumption maps", {
  out <- shared_v2_prepare(shared_v2_fixture(), recipe = "ppt_soil_antecedent_interaction",
    initial_lag = "zero_before_start")
  testthat::expect_equal(length(out$routes), 9)
  for (name in names(out$routes)) {
    route <- out$routes[[name]]
    expected <- if (grepl("-U-T1$", name)) "gauge" else c("gauge", "nwm", "glofas")
    testthat::expect_identical(route$consumed_sources, expected)
    testthat::expect_identical(route$feature_identity_sha256, out$features$feature_identity_sha256)
    testthat::expect_identical(route$direct_feature_identity_sha256, out$features$feature_identity_sha256)
    testthat::expect_identical(route$feature_names, colnames(out$features$X_history))
    testthat::expect_true(route$direct_feature_matrix_prepared)
    testthat::expect_false(route$direct_model_qualified)
    testthat::expect_true(route$required_forecast_direct_retained)
    testthat::expect_false(route$transfer_timing_applied)
  }
  testthat::expect_identical(out$routes[["AL-M-T0"]]$required_transfer_policy, "retain_through_T_remove_from_T_plus_1")
  testthat::expect_identical(out$routes[["AL-M-T1"]]$required_transfer_policy, "retain_in_history_and_forecast")
})

testthat::test_that("weather arithmetic precedes nonlinear transformation and interaction", {
  x <- shared_v2_fixture()
  out <- shared_v2_prepare(x, recipe = "ppt_soil_antecedent_interaction",
    initial_lag = "zero_before_start", scaling = "none", precip_transform = "log1p")
  physical_mean <- sum(1 + (0:30)^2) / 31
  testthat::expect_equal(unname(out$features$raw_future[1, "PPT"]), log1p(physical_mean))
  testthat::expect_gt(abs(out$features$raw_future[1, "PPT"] - mean(log1p(1 + (0:30)^2))), .1)
  testthat::expect_equal(unname(out$features$raw_future[1, "PPT_x_SOIL"]), log1p(physical_mean) * .215)
})

testthat::test_that("input order and irrelevant role labels do not change prepared identities", {
  x <- shared_v2_fixture()
  a <- shared_v2_prepare(x)
  x$history$role <- "calibration"
  x$members$role <- "assessment"
  x$members <- x$members[rev(seq_len(nrow(x$members))), ]
  b <- shared_v2_prepare(x)
  testthat::expect_identical(a, b)
  testthat::expect_false("role" %in% names(formals(shared_inputs_prepare_v2)))
  testthat::expect_error(shared_inputs_prepare_v2(x$history, x$members, x$origin, role = "calibration"), "unused argument")
})

testthat::test_that("future weather cannot alter historical scaling", {
  x <- shared_v2_fixture()
  a <- shared_v2_prepare(x)
  x$members$precip_mm <- x$members$precip_mm * 100
  b <- shared_v2_prepare(x)
  testthat::expect_identical(a$features$X_history, b$features$X_history)
  testthat::expect_identical(a$features$feature_spec$center, b$features$feature_spec$center)
  testthat::expect_false(identical(a$features$feature_identity_sha256, b$features$feature_identity_sha256))
})

for (bad in c("hidden_finite", "missing_observed", "negative", "nan", "infinite", "mask_numeric", "mask_na")) {
  local({
    failure <- bad
    testthat::test_that(paste("invalid observation contract is refused:", failure), {
      x <- shared_v2_fixture()
      if (failure == "hidden_finite") x$history$gauge_observed[1] <- FALSE
      if (failure == "missing_observed") x$history$gauge_cms[1] <- NA_real_
      if (failure == "negative") x$history$gauge_cms[1] <- -1
      if (failure == "nan") { x$history$gauge_cms[1] <- NaN; x$history$gauge_observed[1] <- FALSE }
      if (failure == "infinite") x$history$gauge_cms[1] <- Inf
      if (failure == "mask_numeric") x$history$gauge_observed <- rep(1, 5)
      if (failure == "mask_na") x$history$gauge_observed[1] <- NA
      testthat::expect_error(shared_v2_prepare(x), "gauge")
    })
  })
}

for (bad in c("missing", "history_gap", "soil_range", "forecast_missing", "wrong_day", "wrong_issue", "wrong_cycle",
              "wrong_contract", "duplicate_member", "fractional_member", "endpoint", "interval", "operator")) {
  local({
    failure <- bad
    testthat::test_that(paste("invalid weather/calendar contract is refused:", failure), {
      x <- shared_v2_fixture()
      if (failure == "missing") x$history$ppt_mm[2] <- NA_real_
      if (failure == "history_gap") x$history <- x$history[-2, ]
      if (failure == "soil_range") x$history$soil_m3_m3[1] <- 1.1
      if (failure == "forecast_missing") x$members <- x$members[-1, ]
      if (failure == "wrong_day") x$members$target_date[1] <- "1993-01-07"
      if (failure == "wrong_issue") x$members$weather_issue_date[1] <- x$origin
      if (failure == "wrong_cycle") x$members$weather_cycle_hour_utc[1] <- 6
      if (failure == "wrong_contract") x$members$time_contract[1] <- "gefs_point_daily_v2_calendar_start_utc_common_6h"
      if (failure == "duplicate_member") x$members$member[1] <- 1
      if (failure == "fractional_member") x$members$member[1] <- .5
      if (failure == "endpoint") x$members$last_native_endpoint_hours[868] <- 696
      if (failure == "interval") x$members$interval_end_utc[1] <- x$members$interval_start_utc[1]
      if (failure == "operator") x$members$soil_daily_statistic[1] <- "24_hour_mean"
      testthat::expect_error(shared_v2_prepare(x))
    })
  })
}

testthat::test_that("an explicit 2010 diagnostic view never claims full-history preparation", {
  x <- shared_v2_fixture("2010-01-01")
  out <- shared_inputs_prepare_v2(x$history, x$members, x$origin, diagnostic_start = "2010-01-01")
  testthat::expect_true(out$diagnostic_view)
  testthat::expect_identical(out$declared_history_start, "1993-01-01")
  testthat::expect_identical(out$effective_history_start, "2010-01-01")
  testthat::expect_equal(length(out$calendar$state_dates), 5)
  testthat::expect_error(shared_inputs_prepare_v2(x$history, x$members, x$origin), "complete declared calendar")
  testthat::expect_error(shared_inputs_prepare_v2(x$history, x$members, x$origin, diagnostic_start = "2009-01-01"), "no earlier than 2010")
  testthat::expect_error(shared_inputs_prepare_v2(x$history, x$members, x$origin, history_start = "2010-01-01"), "common 1993")
})

testthat::test_that("only an explicit fixture can vary the declared history start", {
  x <- shared_v2_fixture("2011-01-01")
  out <- shared_v2_prepare(x, history_start = "2011-01-01")
  testthat::expect_true(out$synthetic_fixture)
  testthat::expect_identical(out$declared_history_start, "2011-01-01")
})

testthat::test_that("antecedent feature construction has the unchanged explicit lag rule", {
  x <- shared_v2_fixture()
  testthat::expect_error(shared_v2_prepare(x, recipe = "ppt_soil_antecedent"), "explicit initial_lag")
  out <- shared_v2_prepare(x, recipe = "ppt_soil_antecedent", initial_lag = "zero_before_start", scaling = "none")
  testthat::expect_equal(unname(out$features$raw_future[1, "PPT_antecedent3"]), 4)
})

testthat::test_that("an ambiguous legacy origin column is rejected even if it looks correct", {
  x <- shared_v2_fixture()
  x$members$origin <- x$origin
  testthat::expect_error(shared_v2_prepare(x), "Ambiguous legacy weather origin")
  x$members$origin <- as.character(as.Date(x$origin) - 1)
  testthat::expect_error(shared_v2_prepare(x), "Ambiguous legacy weather origin")
})

testthat::test_that("feature dependency resolves independently of current working directory", {
  directory <- tempfile("unrelated-working-directory-"); dir.create(directory)
  old <- getwd(); on.exit({ setwd(old); unlink(directory, recursive = TRUE) }, add = TRUE)
  module <- normalizePath(testthat::test_path("..", "..", "R", "calibration", "shared_inputs_v2.R"))
  owner <- new.env(parent = globalenv())
  source(module, local = owner)
  setwd(directory)
  x <- shared_v2_fixture()
  out <- owner$shared_inputs_prepare_v2(x$history, x$members, x$origin, synthetic_fixture = TRUE)
  testthat::expect_equal(nrow(out$features$X_history), 5)
})
