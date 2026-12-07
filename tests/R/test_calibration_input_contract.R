source(testthat::test_path("..", "..", "R", "calibration", "input_contract.R"))

input_fixture_frames <- function() {
  list(history = data.frame(date = as.character(as.Date("1993-01-01") + 0:4),
    ppt_mm = as.numeric(1:5), soil_m3_m3 = (1:5) / 10),
    forecast = data.frame(date = as.character(as.Date("1993-01-06") + 0:2),
      ppt_mm = c(10, 20, 30), soil_m3_m3 = c(.6, .7, .8)))
}

input_fixture_bundle <- function() {
  root <- tempfile("issued-contract-"); dir.create(root)
  origin <- "1993-01-05"
  history <- input_fixture_frames()$history
  history$ppt_mm_source_id <- "prism_ppt"; history$soil_m3_m3_source_id <- "era5_land_soil"
  history_path <- file.path(root, "history.csv")
  utils::write.csv(history, history_path, row.names = FALSE)
  days <- as.Date(origin) + 1:28
  members <- do.call(rbind, lapply(seq_along(days), function(i) data.frame(
    origin = origin, target_date = as.character(days[i]), forecast_day = i, member = 0:30,
    precip_mm = i + (0:30) / 100, soil_m3_m3 = .2 + (0:30) / 1000,
    interval_start_utc = paste0(days[i], "T00:00:00Z"),
    interval_end_utc = paste0(days[i] + 1, "T00:00:00Z"),
    native_precip_intervals = 4, native_soil_samples = 4,
    soil_daily_statistic = "six_hour_right_endpoint_mean",
    time_contract = "gefs_point_daily_v2_calendar_start_utc_common_6h")))
  forecast <- data.frame(date = as.character(days), ppt_mm = 1:28 + .15, soil_m3_m3 = .215)
  mean_path <- file.path(root, "issued_mean.csv"); member_path <- file.path(root, "issued_members.csv")
  utils::write.csv(forecast, mean_path, row.names = FALSE); utils::write.csv(members, member_path, row.names = FALSE)
  id <- function(path) list(path = path, sha256 = calibration_input_sha256(path))
  refs <- list("inputs/covariates_forecast_mean.csv" = id(mean_path),
    "inputs/covariates_forecast_members.csv" = id(member_path),
    "verification/usgs_daily.csv" = list(path = file.path(root, "intentionally_absent.csv"), sha256 = paste(rep("0", 64), collapse = "")))
  manifest <- list(schema_version = 1L, kind = "common_1993_model_input_view", origin = origin,
    status = "data_qualified", start = "1993-01-01", end = origin, rows = 5L,
    history_file = id(history_path), forecast_and_verification_inputs = refs,
    model_fitting_authorized = FALSE)
  manifest_path <- file.path(root, "manifest.json")
  jsonlite::write_json(manifest, manifest_path, auto_unbox = TRUE, pretty = TRUE)
  list(root = root, origin = origin, manifest = manifest, path = manifest_path,
    history = history, forecast = forecast, members = members, id = id)
}

input_fixture_rewrite <- function(fixture, field, frame) {
  if (field == "history") {
    path <- fixture$manifest$history_file$path
    utils::write.csv(frame, path, row.names = FALSE)
    fixture$manifest$history_file <- fixture$id(path)
  } else {
    key <- if (field == "members") "inputs/covariates_forecast_members.csv" else "inputs/covariates_forecast_mean.csv"
    path <- fixture$manifest$forecast_and_verification_inputs[[key]]$path
    utils::write.csv(frame, path, row.names = FALSE)
    fixture$manifest$forecast_and_verification_inputs[[key]] <- fixture$id(path)
  }
  jsonlite::write_json(fixture$manifest, fixture$path, auto_unbox = TRUE, pretty = TRUE)
  fixture
}

testthat::test_that("preceding-day antecedents cross from available history into issued forecasts correctly", {
  x <- input_fixture_frames()
  out <- calibration_build_features(x$history, x$forecast, "1993-01-05",
    "ppt_soil_antecedent_interaction", scaling = "none", initial_lag = "zero_before_start", horizon = 3L)
  testthat::expect_equal(out$raw_history[, "PPT_antecedent3"], c(0, 1/3, 1, 2, 3))
  testthat::expect_equal(out$raw_future[, "PPT_antecedent3"], c(4, 19/3, 35/3))
  testthat::expect_equal(out$raw_future[, "PPT_x_SOIL"], c(6, 14, 24))
  testthat::expect_identical(colnames(out$X_history), c("PPT", "SOIL", "PPT_antecedent3", "PPT_x_SOIL"))
  testthat::expect_equal(nrow(out$X_history), 5L)
})

testthat::test_that("carry-in uses measured days and never silently changes the history start", {
  x <- input_fixture_frames()
  carry <- data.frame(date = as.character(as.Date("1992-12-29") + 0:2), ppt_mm = c(7, 8, 9))
  out <- calibration_build_features(x$history, x$forecast, "1993-01-05", "ppt_soil_antecedent",
    scaling = "none", initial_lag = "carry_in", carry_in = carry, horizon = 3L)
  testthat::expect_equal(out$raw_history[1:3, "PPT_antecedent3"], c(8, 6, 4))
  testthat::expect_error(calibration_build_features(x$history, x$forecast, "1993-01-05",
    "ppt_soil_antecedent", horizon = 3L), "explicit initial_lag")
  testthat::expect_error(calibration_build_features(x$history, x$forecast, "1993-01-05",
    "ppt_soil_antecedent", initial_lag = "carry_in", carry_in = carry[-1, ], horizon = 3L), "exact preceding")
})

testthat::test_that("vectorized antecedents match independent date-by-date physical means and scaling", {
  start <- as.Date("1993-01-01"); origin <- start + 53L
  h <- data.frame(date = as.character(start + 0:53),
    ppt_mm = 3 + 2 * sin((0:53) / 3), soil_m3_m3 = .3 + .1 * cos((0:53) / 9))
  f <- data.frame(date = as.character(origin + 1:28),
    ppt_mm = 30 + 20 * sin((1:28) / 5), soil_m3_m3 = .4 + .2 * cos((1:28) / 7))
  for (k in c(1L, 3L, 7L)) for (initial in c("zero_before_start", "carry_in")) {
    carry <- data.frame(date = as.character(start - k:1L), ppt_mm = 11 + seq_len(k) / 7)
    physical <- rbind(h, f); dates <- as.Date(physical$date)
    source_dates <- if (initial == "carry_in") c(as.Date(carry$date), dates) else dates
    source_values <- if (initial == "carry_in") c(carry$ppt_mm, physical$ppt_mm) else physical$ppt_mm
    antecedent <- numeric(length(dates))
    for (i in seq_along(dates)) {
      values <- numeric(k)
      for (lag in seq_len(k)) {
        position <- which(source_dates == dates[i] - lag)
        values[lag] <- if (length(position)) source_values[position] else 0
      }
      antecedent[i] <- mean(values)
    }
    for (transform in c("identity", "log1p")) for (scaling in c("none", "sd", "zscore")) {
      fun <- if (transform == "identity") identity else log1p
      raw <- cbind(PPT = fun(physical$ppt_mm), SOIL = physical$soil_m3_m3,
        antecedent = fun(antecedent), PPT_x_SOIL = fun(physical$ppt_mm) * physical$soil_m3_m3)
      colnames(raw)[3L] <- paste0("PPT_antecedent", k)
      center <- if (scaling == "zscore") colMeans(raw[1:54, , drop = FALSE]) else rep(0, 4)
      spread <- if (scaling == "none") rep(1, 4) else apply(raw[1:54, , drop = FALSE], 2L, stats::sd)
      reference <- sweep(sweep(raw, 2L, center, "-"), 2L, spread, "/")
      actual <- calibration_build_features(h, f, as.character(origin), "ppt_soil_antecedent_interaction",
        antecedent_days = k, scaling = scaling, initial_lag = initial, carry_in = carry,
        precip_transform = transform)
      testthat::expect_lt(max(abs(rbind(actual$raw_history, actual$raw_future) - raw)), 1e-12)
      testthat::expect_lt(max(abs(rbind(actual$X_history, actual$X_future) - reference)), 1e-12)
    }
  }
})

testthat::test_that("scaling uses only the historical prefix and transforms precede interaction", {
  x <- input_fixture_frames()
  out <- calibration_build_features(x$history, x$forecast, "1993-01-05", horizon = 3L)
  testthat::expect_equal(out$X_future[, "PPT"], (c(10, 20, 30) - 3) / stats::sd(1:5))
  x$forecast$ppt_mm <- c(1000, 2000, 3000)
  changed <- calibration_build_features(x$history, x$forecast, "1993-01-05", horizon = 3L)
  testthat::expect_identical(changed$X_history, out$X_history)
  testthat::expect_identical(changed$feature_spec$center, out$feature_spec$center)
  transformed <- calibration_build_features(x$history, x$forecast, "1993-01-05",
    "ppt_soil_antecedent_interaction", scaling = "none", precip_transform = "log1p",
    initial_lag = "zero_before_start", horizon = 3L)
  testthat::expect_equal(transformed$raw_future[, "PPT_x_SOIL"], log1p(x$forecast$ppt_mm) * x$forecast$soil_m3_m3)
})

testthat::test_that("date gaps, shifted origins and unavailable lag dates fail rather than impute", {
  x <- input_fixture_frames()
  testthat::expect_error(calibration_build_features(x$history[-3, ], x$forecast, "1993-01-05", horizon = 3L), "date gap")
  testthat::expect_error(calibration_build_features(x$history, x$forecast, "1993-01-06", horizon = 3L), "wrong endpoints")
  testthat::expect_error(calibration_build_features(x$history[1:4, ], x$forecast, "1993-01-05",
    "ppt_soil_antecedent", history_end = "1993-01-04", initial_lag = "zero_before_start", horizon = 3L), "antecedent date is unavailable")
  x$forecast$ppt_mm[2] <- NA_real_
  testthat::expect_error(calibration_build_features(x$history, x$forecast, "1993-01-05", horizon = 3L), "invalid physical")
})

testthat::test_that("actual issued means work without PCA or verification files and pending policies block readiness", {
  f <- input_fixture_bundle(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  out <- calibration_prepare_inputs(f$path, f$origin, recipe = "ppt_soil_antecedent", initial_lag = "zero_before_start")
  testthat::expect_equal(dim(out$X_history), c(5L, 3L))
  testthat::expect_equal(dim(out$X_future), c(28L, 3L))
  testthat::expect_false(out$source_contract$future_realized_data_read)
  testthat::expect_false(out$source_contract$verification_read)
  testthat::expect_false(out$readiness$fit_inputs_ready)
  testthat::expect_false(out$readiness$fitting_authorized)
  testthat::expect_setequal(out$readiness$pending, c("interval_alignment_pending", "release_policy_pending"))
  testthat::expect_false(any(grepl("PCA", colnames(out$X_history))))
})

testthat::test_that("source identities and cutoff/configuration mismatches are rejected", {
  f <- input_fixture_bundle(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  testthat::expect_error(calibration_prepare_inputs(f$path, "1993-01-06"), "selected origin")
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin, expected_manifest_sha256 = paste(rep("a", 64), collapse = "")), "identity mismatch")
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin, policy = list(common_start = "2010-01-01")), "1993 start")
  h <- f$history; h$ppt_mm_source_id[3] <- "unidentified_product"
  f <- input_fixture_rewrite(f, "history", h)
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin), "source identities")
})

testthat::test_that("issued-member provenance, arithmetic means and date labels are independently checked", {
  f <- input_fixture_bundle(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  x <- f$forecast; x$ppt_mm[2] <- x$ppt_mm[2] + 1
  f <- input_fixture_rewrite(f, "mean", x)
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin), "actual issued member means")
  f <- input_fixture_rewrite(f, "mean", f$forecast)
  m <- f$members; m$origin[1] <- "1993-01-04"
  f <- input_fixture_rewrite(f, "members", m)
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin), "source/member/time")
  m <- f$members; m$forecast_day[1] <- 2L
  f <- input_fixture_rewrite(f, "members", m)
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin), "daily intervals")
  f <- input_fixture_rewrite(f, "members", f$members)
  cat("\n", file = f$manifest$history_file$path, append = TRUE)
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin), "Source hash mismatch")
})

testthat::test_that("catalogue and release links remain hash-bound and do not discover other runs", {
  f <- input_fixture_bundle(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  catalogue <- file.path(f$root, "catalogue.json")
  jsonlite::write_json(list(origins = list(list(origin = f$origin, manifest = f$id(f$path)))), catalogue, auto_unbox = TRUE)
  release <- file.path(f$root, "release.json")
  jsonlite::write_json(list(catalogue = f$id(catalogue)), release, auto_unbox = TRUE)
  out <- calibration_prepare_inputs(release, f$origin)
  testthat::expect_equal(out$origin, f$origin)
  testthat::expect_error(calibration_prepare_inputs(catalogue, "1993-02-01"), "absent or duplicated")
})

testthat::test_that("declared availability is checked and never supplies model authorization", {
  f <- input_fixture_bundle(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  policy <- list(interval = list(status = "approximate_accepted", evidence = "synthetic interval witness"),
    release = list(status = "declared", decision_time_utc = "1993-01-05T23:30:00Z",
      gefs_available_utc = "1993-01-05T06:00:00Z", historical_available_through = f$origin,
      latest_history_interval_end_utc = "1993-01-05T12:00:00Z", historical_available_utc = "1993-01-05T18:00:00Z",
      historical_evidence = "synthetic noon-ending historical intervals, not a UTC-start calendar",
      evidence = "synthetic release witness"))
  out <- calibration_prepare_inputs(f$path, f$origin, policy = policy)
  testthat::expect_true(out$readiness$fit_inputs_ready)
  testthat::expect_false(out$readiness$fitting_authorized)
  policy$release$decision_time_utc <- "1993-01-05T03:00:00Z"
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin, policy = policy), "cannot support")
  policy$release$status <- "pending"; policy$history_end <- "1993-01-04"
  trimmed <- calibration_prepare_inputs(f$path, f$origin, policy = policy)
  testthat::expect_equal(nrow(trimmed$history), 4L)
  testthat::expect_false(trimmed$readiness$fit_inputs_ready)
  testthat::expect_true("historical_to_origin_bridge_not_qualified" %in% trimmed$readiness$pending)
  testthat::expect_equal(trimmed$feature_spec$center[["PPT"]], 2.5)
})

testthat::test_that("date availability alone never certifies historical interval and publication clocks", {
  f <- input_fixture_bundle(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  policy <- list(interval = list(status = "approximate_accepted", evidence = "synthetic interval witness"),
    release = list(status = "declared", decision_time_utc = "1993-01-05T23:30:00Z",
      gefs_available_utc = "1993-01-05T06:00:00Z", historical_available_through = f$origin, evidence = "synthetic release"))
  missing <- calibration_prepare_inputs(f$path, f$origin, policy = policy)
  testthat::expect_false(missing$readiness$fit_inputs_ready)
  testthat::expect_true("historical_interval_and_release_clocks_pending" %in% missing$readiness$pending)
  policy$release$latest_history_interval_end_utc <- "1993-01-06T00:00:00Z"
  policy$release$historical_available_utc <- "1993-01-06T02:00:00Z"
  policy$release$historical_evidence <- "synthetic next-day publication"
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin, policy = policy), "Historical interval end/publication")
  policy$release$latest_history_interval_end_utc <- "1993-01-05T12:00:00Z"
  policy$release$historical_available_utc <- "1993-01-05T18:00:00Z"
  policy$interval$historical_utc_daily_start_sources <- "soil"
  policy$interval$historical_clock_evidence <- "synthetic independently established UTC daily-start witness"
  testthat::expect_error(calibration_prepare_inputs(f$path, f$origin, policy = policy), "UTC daily-start convention")
})

testthat::test_that("nine-route controls distinguish historical transfer, inapplicable priors and silent reader changes", {
  request <- list(lambda = .97, df_t = .999, df_s1 = .999, df_s2 = .999,
    df_s67 = .999, df_trans = .99999999, df_covs = .99999)
  for (family in c("N", "AL", "exAL")) for (route in c("U-T1", "M-T0", "M-T1")) {
    variant <- paste(family, route, sep = "-")
    r <- if (startsWith(route, "M")) c(request, list(df_discrep = .999, c = 1, epsilon = 365)) else request
    out <- calibration_validate_controls(variant, r)
    testthat::expect_true(out$eligible)
    testthat::expect_true(out$lambda_historical_active)
    testthat::expect_identical(out$lambda_forecast_active, route != "M-T0")
    if (startsWith(route, "M")) testthat::expect_error(calibration_validate_controls(variant, r[names(r) != "epsilon"]), "Missing explicitly")
  }
  testthat::expect_error(calibration_validate_controls("N-U-T1", c(request, list(epsilon = 365))), "Inapplicable")
  request$df_covs <- 1 - 1e-10
  testthat::expect_error(calibration_validate_controls("N-U-T1", request), "effective-control change")
  witness <- calibration_validate_controls("N-U-T1", request, strict = FALSE)
  testthat::expect_equal(witness$effective$df_covs, 1 - 1e-8)
  request$df_covs <- 1
  qm <- c(request, list(df_discrep = .999, c = 1, epsilon = 365))
  testthat::expect_error(calibration_validate_controls("exAL-M-T0", qm), "effective-control change")
  testthat::expect_false(calibration_validate_controls("N-U-T1", request, strict = FALSE)$exact_static_coefficients_qualified)
})

testthat::test_that("declared transformations are explicit and long-run prior changes are not silently adopted", {
  r <- list(lambda = .97, df_t = .999, df_s1 = .999, df_s2 = .999,
    df_s67 = .999, df_trans = .99999999, df_covs = 1)
  accepted <- calibration_validate_controls("N-U-T1", r, declared_changes = list(df_covs = 1 - 1e-8))
  testthat::expect_true(accepted$eligible)
  testthat::expect_error(calibration_validate_controls("N-U-T1", r, effective = r), "reader mismatch")
  testthat::expect_error(calibration_validate_controls("N-U-T1", r,
    declared_changes = list(df_covs = 1 - 1e-8), coefficient_prior_policy = "long_run"), "prior_mapping")
})

testthat::test_that("Gaussian IW mean and precision match hand-worked two-dimensional identities", {
  W <- diag(c(2, 4)); U <- diag(c(1, 3))
  out <- calibration_covariance_witness("N-M-T0", W, c = 2, epsilon = 10,
    stage = "tail", common_dim = 1L, innovation = U)
  testthat::expect_equal(out$nu0, 16)
  testthat::expect_equal(out$S0, diag(c(40, 80)))
  testthat::expect_equal(out$prior_covariance_mean, diag(c(40, 80)) / 13)
  testthat::expect_equal(out$expected_prior_precision, diag(c(.4, .2)))
  testthat::expect_equal(out$state_pseudo_covariance, diag(c(2.5, 5)))
  testthat::expect_equal(out$posterior_covariance_mean, diag(c(41, 83)) / 14)
})

testthat::test_that("quantile covariance map and expected precision remain dimension aware and nonconjugacy-labelled", {
  W <- diag(c(2, 4)); U <- diag(c(1, 3))
  out <- calibration_covariance_witness("exAL-M-T0", W, c = 2, epsilon = 10,
    stage = "tail", common_dim = 1L, innovation = U)
  expected <- diag(c(41, 83)) / 11
  testthat::expect_equal(out$covariance_mean_used, expected)
  testthat::expect_equal(out$expected_precision_used, 1.3 * solve(expected))
  testthat::expect_false(out$conjugate_posterior_claimed)
  testthat::expect_false(out$epsilon_is_observed_year)
  a <- calibration_covariance_witness("AL-M-T0", diag(21), 1, 30)
  b <- calibration_covariance_witness("AL-M-T0", diag(14), 1, 30, stage = "tail")
  testthat::expect_equal(a$implied_nu / 30, 52 / 30)
  testthat::expect_equal(b$implied_nu / 30, 45 / 30)
  testthat::expect_error(calibration_covariance_witness("N-U-T1", W, 1, 365), "inapplicable")
  testthat::expect_error(calibration_covariance_witness("N-M-T0", W, 1, 365), "shape")
  testthat::expect_error(calibration_covariance_witness("N-M-T0", diag(c(0, 1)), 1, 365,
    stage = "tail", common_dim = 1L), "not admissible")
})
