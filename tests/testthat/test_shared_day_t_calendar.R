# A five-day, explicitly synthetic preparation fixture. This file runs no model
# fits and does not qualify publication clocks, editions or a production reader.
source(testthat::test_path("..", "..", "R/calibration/shared_inputs_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_product_forecasts_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_model_inputs.R"))

day_t_scalar_fixture <- function() {
  origin <- as.Date("1993-01-05")
  history <- data.frame(date = as.character(origin - 4:0), ppt_mm = as.numeric(1:5),
    soil_m3_m3 = .1 + (1:5)/100, gauge_cms = as.numeric(1:5),
    nwm_cms = as.numeric(2:6), glofas_cms = as.numeric(3:7),
    gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  spec <- shared_mean_weather_v3_specification()
  target <- origin + seq_len(28L)
  days <- data.frame(study_origin = as.character(origin),
    weather_issue_date = as.character(origin - 1), weather_cycle_hour_utc = 0L,
    target_date = as.character(target), forecast_day = seq_len(28L),
    precip_mm = seq_len(28L)/10, soil_m3_m3 = .3,
    interval_start_utc = paste0(target, "T00:00:00Z"),
    interval_end_utc = paste0(target + 1, "T00:00:00Z"),
    native_precip_intervals = 4L, native_soil_samples = 4L,
    first_native_endpoint_hours = 24L*(seq_len(28L) + 1L) + 6L,
    last_native_endpoint_hours = 24L*(seq_len(28L) + 2L),
    soil_daily_statistic = "six_hour_right_endpoint_mean",
    time_contract = spec$time_contract,
    precip_numerical_bound_mm = .01, soil_numerical_bound_m3_m3 = .001)
  native <- expand.grid(day = 1:28, endpoint = 1:4,
    variable = c("SOILW", "APCP"), role = c("provider_perturbed_mean", "control"),
    stringsAsFactors = FALSE)
  native$target_date <- as.character(origin + native$day)
  native$lead_hours <- 24L*(native$day + 1L) + 6L*native$endpoint
  native$native_perturbed_count <- 30L
  native$message_sha256 <- vapply(seq_len(nrow(native)), function(i)
    digest::digest(paste("synthetic-day-T-native", i), algo = "sha256"), "")
  hash <- function(text) digest::digest(paste("synthetic-day-T", text), algo = "sha256")
  summary <- list(schema_version = 1L, kind = spec$kind, definition = spec$definition,
    precision = list(kind = spec$precision_kind, bound_reference = spec$bound_reference,
      rule_sha256 = hash("precision-rule"), assumptions = "Labelled fixture numerical bound"),
    provenance = list(source_inventory_sha256 = hash("inventory"),
      native_qualification_sha256 = hash("native-receipt"), fixed_point_sha256 = hash("point"),
      native_fields = native[, spec$native_columns]), days = days[, spec$daily_columns])
  products <- function(n, members) {
    values <- data.frame(target_date = as.character(origin + seq_len(n)))
    for (member in members) values[[sprintf("member_%02d", member)]] <- seq_len(n) + member/10
    values
  }
  list(origin = as.character(origin), history = history, summary = summary,
    nwm = products(8L, 1:7), glofas = products(28L, 0:50))
}

day_t_prepare <- function(fixture) shared_inputs_prepare_mean_v3(
  fixture$history, fixture$summary, fixture$origin, synthetic_fixture = TRUE)

testthat::test_that("scalar weather and all nine mappings retain state T with source-specific final masks", {
  f <- day_t_scalar_fixture()
  for (source in c("gauge", "nwm")) {
    f$history[[paste0(source, "_cms")]][5] <- NA_real_
    f$history[[paste0(source, "_observed")]][5] <- FALSE
  }
  view <- day_t_prepare(f)
  testthat::expect_identical(view$calendar$state_endpoint, f$origin)
  testthat::expect_identical(view$calendar$last_observed_dates_within_view$gauge, "1993-01-04")
  testthat::expect_identical(view$calendar$last_observed_dates_within_view$nwm, "1993-01-04")
  testthat::expect_identical(view$calendar$last_observed_dates_within_view$glofas, f$origin)
  testthat::expect_identical(view$calendar$forecast_dates,
    as.character(as.Date(f$origin) + seq_len(28L)))
  products <- shared_inputs_attach_products_v2(view, f$nwm, f$glofas)
  settings <- list(enabled = TRUE, feature_names = colnames(view$features$X_history),
    prior_variance = 1, discount = 1 - 1e-10)
  repo <- normalizePath(testthat::test_path("..", ".."))
  for (variant in names(view$routes)) {
    mapped <- shared_model_inputs(view, products, variant, settings, repo_root = repo)
    testthat::expect_true(mapped$synthetic_fixture)
    testthat::expect_equal(mapped$T, 5L)
    testthat::expect_identical(tail(mapped$dates_hist, 1L), as.Date(f$origin))
    testthat::expect_identical(mapped$forecast_start_date, as.Date(f$origin) + 1)
    testthat::expect_true(is.na(tail(mapped$y, 1L)))
    testthat::expect_false(mapped$observed_mask[5, "gauge"])
    testthat::expect_false(mapped$observed_mask[5, "nwm"])
    testthat::expect_true(mapped$observed_mask[5, "glofas"])
    testthat::expect_identical(mapped$X, view$features$X_history)
    testthat::expect_identical(mapped$X_future, view$features$X_future)
    testthat::expect_true(all(is.finite(mapped$X[5, ])))
    testthat::expect_identical(unname(mapped$legacy_frame$observed_mask[, 5]),
      if (grepl("-U-T1$", variant)) FALSE else c(FALSE, TRUE, FALSE))
    testthat::expect_identical(rownames(mapped$legacy_frame$observed_mask),
      if (grepl("-U-T1$", variant)) "USGS" else c("USGS", "GloFAS", "NWS3.0"))
    testthat::expect_true(mapped$direct_regression$forecast_direct_active)
    testthat::expect_identical(mapped$forecast$K_vec, c(nws = 8L, glofas = 28L))
    testthat::expect_true(all(is.na(mapped$forecast$nws_members[9:28, ])))
    testthat::expect_false(mapped$binding$historical_availability_qualified)
    testthat::expect_false(mapped$binding$production_fitting_authorized)
    if (grepl("^(AL|exAL)-U-T1$", variant)) testthat::expect_identical(
      mapped$direct_regression$univariate_quantile_forecast_rule, "historical_discount")
  }
  testthat::expect_length(view$routes, 9L)
  testthat::expect_false(view$fit_inputs_ready)
  testthat::expect_false(view$source_contract$publication_availability_qualified)
})

testthat::test_that("an all-response gap at T advances the state without fabricating observations", {
  f <- day_t_scalar_fixture()
  for (source in c("gauge", "nwm", "glofas")) {
    f$history[[paste0(source, "_cms")]][5] <- NA_real_
    f$history[[paste0(source, "_observed")]][5] <- FALSE
  }
  view <- day_t_prepare(f)
  testthat::expect_equal(nrow(view$features$X_history), 5L)
  testthat::expect_true(all(is.na(view$observations$raw_cms[5, ])))
  testthat::expect_false(any(view$observations$observed[5, ]))
  testthat::expect_identical(view$calendar$state_endpoint, f$origin)
  testthat::expect_identical(view$calendar$forecast_dates[1], "1993-01-06")
})

testthat::test_that("response masking cannot supply missing weather or conceal finite response values", {
  f <- day_t_scalar_fixture()
  f$history$gauge_cms[5] <- NA_real_; f$history$gauge_observed[5] <- FALSE
  f$history$ppt_mm[5] <- NA_real_
  testthat::expect_error(day_t_prepare(f), "finite physical weather")
  f <- day_t_scalar_fixture(); f$history$gauge_observed[5] <- FALSE
  testthat::expect_error(day_t_prepare(f))
})
