source(testthat::test_path("..", "..", "R", "calibration", "input_contract.R"))
source(testthat::test_path("..", "..", "R", "calibration", "gaussian_inputs.R"))

gaussian_input_fixture <- function() {
  root <- tempfile("gaussian-issued-"); dir.create(root)
  history_dates <- as.Date("1993-01-01") + 0:39; origin <- as.character(tail(history_dates, 1))
  future <- as.Date(origin) + 1:28
  history <- data.frame(date = as.character(history_dates), usgs_cms = as.numeric(0:39),
    nws_cms = as.numeric(1:40), glofas_cms = as.numeric(2:41),
    ppt_mm = as.numeric(1:40), soil_m3_m3 = .2 + (1:40) / 1000,
    ppt_mm_source_id = "prism_ppt", soil_m3_m3_source_id = "era5_land_soil")
  for (key in c("usgs_cms", "nws_cms", "glofas_cms")) history[[paste0(key, "_log1p")]] <- log1p(history[[key]])
  id <- function(path) list(path = path, sha256 = calibration_input_sha256(path))
  csv <- function(name, value) { p <- file.path(root, name); utils::write.csv(value, p, row.names = FALSE); id(p) }
  weather <- do.call(rbind, lapply(1:28, function(i) data.frame(origin = origin,
    target_date = as.character(future[i]), forecast_day = i, member = 0:30,
    precip_mm = i + (0:30) / 100, soil_m3_m3 = .2 + (0:30) / 1000,
    interval_start_utc = paste0(future[i], "T00:00:00Z"), interval_end_utc = paste0(future[i] + 1, "T00:00:00Z"),
    native_precip_intervals = 4, native_soil_samples = 4,
    soil_daily_statistic = "six_hour_right_endpoint_mean", time_contract = "gefs_point_daily_v2_calendar_start_utc_common_6h")))
  nws <- data.frame(target_date = as.character(future[1:8])); glofas <- data.frame(target_date = as.character(future))
  for (j in 1:7) nws[[sprintf("member_%02d", j)]] <- as.numeric(1:8 + j)
  for (j in 0:50) glofas[[sprintf("member_%02d", j)]] <- as.numeric(1:28 + j)
  refs <- list("inputs/nws_members.csv" = csv("nws.csv", nws), "inputs/glofas_members.csv" = csv("glofas.csv", glofas),
    "inputs/covariates_forecast_members.csv" = csv("weather.csv", weather),
    "inputs/covariates_forecast_mean.csv" = csv("weather_mean.csv", data.frame(date = as.character(future), ppt_mm = 1:28 + .15, soil_m3_m3 = .215)),
    "verification/usgs_daily.csv" = list(path = file.path(root, "missing_verification.csv"), sha256 = paste(rep("0", 64), collapse = "")))
  manifest <- list(kind = "common_1993_model_input_view", status = "data_qualified", origin = origin,
    start = "1993-01-01", end = origin, rows = 40L, history_file = csv("history.csv", history),
    forecast_and_verification_inputs = refs)
  manifest_path <- file.path(root, "manifest.json"); jsonlite::write_json(manifest, manifest_path, auto_unbox = TRUE)
  policy <- list(interval = list(status = "approximate_accepted", evidence = "synthetic interval fixture"),
    release = list(status = "declared", decision_time_utc = paste0(origin, "T23:30:00Z"),
      gefs_available_utc = paste0(origin, "T06:00:00Z"), historical_available_through = origin,
      latest_history_interval_end_utc = paste0(origin, "T12:00:00Z"),
      historical_available_utc = paste0(origin, "T18:00:00Z"),
      historical_evidence = "synthetic noon-ending intervals; not an asserted real-source UTC calendar",
      evidence = "synthetic release fixture", products = list(
        nwm = list(status = "declared", available_utc = paste0(origin, "T18:00:00Z"), evidence = "synthetic NWM availability"),
        glofas = list(status = "declared", available_utc = paste0(origin, "T06:00:00Z"), evidence = "synthetic GloFAS availability"))))
  spec <- list(schema_version = 1L, manifest_path = manifest_path, expected_manifest_sha256 = calibration_input_sha256(manifest_path),
    origin = origin, recipe = "ppt_soil_antecedent", policy = policy, initial_lag = "zero_before_start", scaling = "none")
  path <- file.path(root, "spec.json"); jsonlite::write_json(spec, path, auto_unbox = TRUE)
  list(root = root, path = path, spec = spec, manifest = manifest, history = history, nws = nws, glofas = glofas, id = id)
}

testthat::test_that("Gaussian U and M loaders consume common history and memberwise log1p forecasts", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_))
  u <- calibration_gaussian_load_inputs(f$path, "N-U-T1")
  m <- calibration_gaussian_load_inputs(f$path, "N-M-T1")
  testthat::expect_equal(m$T, 40L)
  testthat::expect_equal(u$y, log1p(f$history$usgs_cms))
  testthat::expect_equal(m$retros$nws, log1p(f$history$nws_cms))
  testthat::expect_equal(u$X_hist, m$X)
  testthat::expect_equal(dim(m$forecast$nws_members), c(28L, 7L))
  testthat::expect_equal(dim(m$forecast$glofas_members), c(28L, 51L))
  testthat::expect_equal(m$forecast$nws_members[1:8, ], log1p(as.matrix(f$nws[, -1])))
  testthat::expect_true(all(is.na(m$forecast$nws_members[9:28, ])))
  testthat::expect_equal(u$forecast$nws, rowMeans(log1p(as.matrix(f$nws[, -1]))))
  testthat::expect_false(isTRUE(all.equal(u$forecast$nws, log1p(rowMeans(as.matrix(f$nws[, -1]))))))
  testthat::expect_equal(m$forecast$K_vec, c(nws = 8L, glofas = 28L))
  testthat::expect_equal(as.character(u$dates_hist[c(1, 40)]), c("1993-01-01", f$spec$origin))
  testthat::expect_equal(unname(u$X_future[1, "PPT_antecedent3"]), 39)
  testthat::expect_false(m$calibration$readiness$fitting_authorized)
  testthat::expect_false(any(grepl("PCA", colnames(m$X))))
})

testthat::test_that("actual opt-in branches bypass legacy paths without changing unset branches", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  code_root <- normalizePath(testthat::test_path("..", ".."))
  withr::local_envvar(c(CALIBRATION_CODE_ROOT = code_root, CALIBRATION_INPUT_SPEC = f$path,
    CALIBRATION_INPUT_SPEC_SHA256 = calibration_input_sha256(f$path), UNIFIED_CUTOFF_DATE = f$spec$origin,
    NDLM_FORECAST_TRANSFER_MODE = "drop", NDLM_SHARED_INPUT_ROOT = "/path/that/does/not/exist"))
  e <- new.env(parent = globalenv())
  sys.source(file.path(code_root, "R/unified/families/ndlm_main/01_inputs.R"), e)
  sys.source(file.path(code_root, "R/unified/families/ndlm_univar/01_inputs.R"), e)
  m <- e$ndlm_theory_load_inputs(28L)
  u <- e$ndlm_univar_load_inputs(list(horizon_cap = 28L, forecast_transfer_mode = "keep"))
  testthat::expect_identical(m$calibration$variant, "N-M-T0")
  testthat::expect_identical(u$calibration$variant, "N-U-T1")
  testthat::expect_equal(u$X_hist, m$X)
  Sys.unsetenv("CALIBRATION_INPUT_SPEC")
  e$ndlm_theory_find_input <- function(...) stop("legacy Gaussian M path", call. = FALSE)
  e$ndlm_univar_find_input <- function(...) stop("legacy Gaussian U path", call. = FALSE)
  testthat::expect_error(e$ndlm_theory_load_inputs(), "legacy Gaussian M path")
  testthat::expect_error(e$ndlm_univar_load_inputs(list()), "legacy Gaussian U path")
})

testthat::test_that("pending decisions, spec/cutoff mismatch and changed identities stop active consumers", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_))
  testthat::expect_error(calibration_gaussian_load_inputs(f$path, "N-U-T1", expected_spec_sha256 = paste(rep("a", 64), collapse = "")), "specification hash")
  f$spec$policy$interval$status <- "pending"
  jsonlite::write_json(f$spec, f$path, auto_unbox = TRUE)
  testthat::expect_error(calibration_gaussian_load_inputs(f$path, "N-M-T0"), "refuses pending")
  f$spec$policy$interval$status <- "approximate_accepted"; f$spec$variant <- "N-M-T0"
  jsonlite::write_json(f$spec, f$path, auto_unbox = TRUE)
  testthat::expect_error(calibration_gaussian_load_inputs(f$path, "N-M-T1"), "active variant")
  Sys.setenv(UNIFIED_CUTOFF_DATE = "1993-02-10")
  testthat::expect_error(calibration_gaussian_load_inputs(f$path, "N-M-T0"), "active cutoff")
})

testthat::test_that("discharge dates, member identities and physical values must match the pinned origin", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_))
  p <- f$manifest$forecast_and_verification_inputs[["inputs/nws_members.csv"]]$path
  bad <- f$nws; bad$member_01[1] <- -1
  utils::write.csv(bad, p, row.names = FALSE)
  identity <- f$id(p)
  testthat::expect_error(calibration_gaussian_member_matrix(identity, f$spec$origin, "nws"), "physical discharge")
  bad <- f$nws; bad$target_date[3] <- bad$target_date[2]
  utils::write.csv(bad, p, row.names = FALSE)
  testthat::expect_error(calibration_gaussian_member_matrix(f$id(p), f$spec$origin, "nws"), "target dates")
  bad <- f$nws; names(bad)[2] <- "member_99"
  utils::write.csv(bad, p, row.names = FALSE)
  testthat::expect_error(calibration_gaussian_member_matrix(f$id(p), f$spec$origin, "nws"), "required columns")
})

testthat::test_that("prepared M inputs construct the actual day-eight/day-nine state mappings without fitting", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_))
  inputs <- calibration_gaussian_load_inputs(f$path, "N-M-T1")
  e <- new.env(parent = baseenv())
  sys.source(testthat::test_path("..", "..", "R/unified/families/ndlm_main/03_vb_updates.R"), e)
  sys.source(testthat::test_path("..", "..", "R/unified/families/ndlm_main/07_state_registry.R"), e)
  constants <- list(period = 363.5854, harmonics = c(1, 2, 1/6.8068493),
    lambda = .97, df_t = .999, df_s1 = .999, df_s2 = .999, df_s67 = .999,
    df_trans = .99999999, df_covs = .99999, df_discrep = .999, forecast_transfer_mode = "keep")
  keep <- e$ndlm_exact_build_registry(inputs, constants)
  constants$forecast_transfer_mode <- "drop"
  drop <- e$ndlm_exact_build_registry(inputs, constants)
  testthat::expect_equal(keep$hist_dim, 25L)
  testthat::expect_equal(vapply(keep$lead_specs[c(8, 9)], `[[`, integer(1), "state_dim"), c(25L, 18L))
  testthat::expect_equal(vapply(drop$lead_specs[c(8, 9)], `[[`, integer(1), "state_dim"), c(21L, 14L))
  testthat::expect_equal(dim(keep$forecast_G[[9]]), c(18L, 25L))
  testthat::expect_equal(dim(drop$forecast_G[[9]]), c(14L, 21L))
  zeta <- keep$idx_hist$zeta
  testthat::expect_equal(unname(keep$hist_G_list[[2]][zeta, zeta]), .97)
  testthat::expect_equal(unname(drop$hist_G_list[[2]][zeta, zeta]), .97)
  testthat::expect_equal(unname(keep$forecast_G[[1]][keep$lead_specs[[1]]$idx_zeta, keep$idx_hist$psi]),
    as.numeric(inputs$X_future[1, ]))
})

testthat::test_that("every consumed product must be published after issuance and before the decision", {
  f <- gaussian_input_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  withr::local_envvar(c(UNIFIED_CUTOFF_DATE = NA_character_))
  for (variant in c("N-U-T1", "N-M-T0", "N-M-T1")) {
    pending <- f$spec; pending$policy$release$products <- NULL
    jsonlite::write_json(pending, f$path, auto_unbox = TRUE)
    testthat::expect_error(calibration_gaussian_load_inputs(f$path, variant), "nwm_release_pending")
    early <- f$spec
    early$policy$release$decision_time_utc <- paste0(f$spec$origin, "T02:00:00Z")
    early$policy$release$gefs_available_utc <- paste0(f$spec$origin, "T01:00:00Z")
    early$policy$release$latest_history_interval_end_utc <- paste0(f$spec$origin, "T00:00:00Z")
    early$policy$release$historical_available_utc <- paste0(f$spec$origin, "T01:00:00Z")
    jsonlite::write_json(early, f$path, auto_unbox = TRUE)
    testthat::expect_error(calibration_gaussian_load_inputs(f$path, variant), "nwm forecast is unavailable")
  }
  for (source in c("nwm", "glofas")) {
    invalid <- f$spec
    invalid$policy$release$products[[source]]$available_utc <- if (source == "nwm")
      paste0(f$spec$origin, "T10:00:00Z") else paste0(as.Date(f$spec$origin) - 1, "T23:00:00Z")
    jsonlite::write_json(invalid, f$path, auto_unbox = TRUE)
    testthat::expect_error(calibration_gaussian_load_inputs(f$path, "N-M-T1"), "forecast is unavailable")
  }
})
