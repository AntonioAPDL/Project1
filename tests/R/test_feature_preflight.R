# Public preparation/mapping boundary only; every value is a labelled fixture.
source(testthat::test_path("..", "..", "R/calibration/shared_inputs_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_product_forecasts_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_model_inputs.R"))
for (expression in parse(testthat::test_path("test_shared_mean_weather.R"))) {
  if (is.call(expression) && identical(expression[[1]], as.name("<-")) &&
      as.character(expression[[2]]) %in% c("mean_weather_fixture", "prepare_mean_fixture")) eval(expression)
}
preflight_repo <- normalizePath(testthat::test_path("..", ".."))
preflight_fixture <- function(origin = "1993-02-05") {
  x <- mean_weather_fixture()
  change <- as.integer(as.Date(origin) - as.Date(x$origin))
  x$origin <- origin
  dates <- as.character(seq(as.Date("1993-01-01"), as.Date(origin), by = "day"))
  n <- length(dates)
  x$history <- data.frame(date = dates, ppt_mm = as.numeric(seq_len(n) %% 11),
    soil_m3_m3 = .1 + (seq_len(n) %% 13)/1000, gauge_cms = as.numeric(seq_len(n) %% 15),
    nwm_cms = as.numeric(seq_len(n) %% 17), glofas_cms = as.numeric(seq_len(n) %% 19),
    gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  for (key in c("study_origin", "weather_issue_date", "target_date"))
    x$summary$days[[key]] <- as.character(as.Date(x$summary$days[[key]]) + change)
  for (key in c("interval_start_utc", "interval_end_utc"))
    x$summary$days[[key]] <- paste0(as.Date(substr(x$summary$days[[key]], 1, 10)) + change, "T00:00:00Z")
  x$summary$provenance$native_fields$target_date <-
    as.character(as.Date(x$summary$provenance$native_fields$target_date) + change)
  x$nwm$target_date <- as.character(as.Date(x$nwm$target_date) + change)
  x$glofas$target_date <- as.character(as.Date(x$glofas$target_date) + change)
  x$carry <- data.frame(date = c("1992-12-29", "1992-12-30", "1992-12-31"), ppt_mm = c(2, 4, 9))
  envelope <- file.path(preflight_repo, "config/weather_feature_dependency_envelope_20261209.json")
  h <- function(x) digest::digest(x, algo = "sha256")
  x$profile <- list(profile_id = "existing_weather_feature_preflight_v1",
    envelope = list(path = envelope, sha256 = digest::digest(file = envelope, algo = "sha256")),
    physical_source_identities = list(history_precipitation = h("fixture-historical-ppt"),
      history_soil = h("fixture-historical-soil"), forecast_weather = h("fixture-issued-weather"),
      response_history = h("fixture-historical-responses")),
    origin_information_view = list(origin = origin, information_cutoff_utc = paste0(origin, "T23:59:00Z"),
      identity_sha256 = h(paste("unqualified-fixture-view", origin))),
    source_eligibility_masks = list(history_precipitation = rep(FALSE, n), history_soil = rep(FALSE, n),
      forecast_precipitation = rep(FALSE, 28), forecast_soil = rep(FALSE, 28)),
    carry_in_source_identity_sha256 = h("fixture-carry-in"), carry_in_eligible = rep(FALSE, 3))
  x
}
preflight_prepare <- function(x, profile = x$profile, ...) shared_inputs_prepare_mean_v3(
  x$history, x$summary, x$origin, recipe = "ppt_soil_antecedent_interaction",
  antecedent_days = 3L, initial_lag = "carry_in", carry_in = x$carry,
  synthetic_fixture = TRUE, feature_preflight = profile, ...)

testthat::test_that("opt-in preparation retains numerical features and all unqualified flags", {
  x <- preflight_fixture()
  view <- preflight_prepare(x)
  plain <- preflight_prepare(x, profile = NULL)
  testthat::expect_identical(view$features, plain$features)
  testthat::expect_identical(view$observations, plain$observations)
  testthat::expect_identical(view$calendar, plain$calendar)
  testthat::expect_null(plain$feature_preflight)
  testthat::expect_false(view$feature_preflight$source_eligibility_inferred)
  testthat::expect_false(view$fitting_authorized)
  testthat::expect_false(view$fit_inputs_ready)
  testthat::expect_false(view$source_contract$numerical_editions_qualified)
  testthat::expect_false(view$source_contract$publication_availability_qualified)
  testthat::expect_identical(view$feature_preflight$dependency$carry_in, x$carry)
  # An independent numerical check of the first antecedent feature.
  testthat::expect_equal(unname(view$features$raw_history[1, "PPT_antecedent3"]), mean(x$carry$ppt_mm))
  testthat::expect_identical(view$features$feature_spec$scaling_fit_end, x$origin)
})

testthat::test_that("unsupported windows and missing physical carry-in fail at the public boundary", {
  x <- preflight_fixture()
  args <- list(history = x$history, weather_summary = x$summary, origin = x$origin,
    recipe = "ppt_soil_antecedent", initial_lag = "carry_in", carry_in = x$carry,
    synthetic_fixture = TRUE, feature_preflight = x$profile)
  for (window in c(0, 29, 1000000)) {
    args$antecedent_days <- window
    testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "1 through 28")
  }
  args$antecedent_days <- 3L
  args$carry_in <- x$carry[-1, ]
  testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "exactly A preceding")
  args$carry_in <- x$carry; args$carry_in$date[3] <- "1993-01-01"
  testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "excluding the current day")
  args$carry_in <- x$carry; args$initial_lag <- "zero_before_start"
  testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "without zero")
  args$initial_lag <- "carry_in"; args$recipe <- "ppt_squared"
  testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "recipe")
  args$recipe <- "ppt_soil_antecedent"; args$scaling <- "full_series_zscore"
  testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "scaling")
  args$scaling <- "none"; args$precip_transform <- "sqrt"
  testthat::expect_error(do.call(shared_inputs_prepare_mean_v3, args), "transformation")
})

testthat::test_that("a derived identity cannot be reused for different views, sources, masks or values", {
  x <- preflight_fixture(); original <- preflight_prepare(x)
  x$profile$expected_dependency_identity_sha256 <- original$feature_preflight$dependency_identity_sha256
  testthat::expect_identical(preflight_prepare(x), original)
  for (change in c("source", "view", "eligibility", "response_mask", "training", "carry")) {
    bad <- x
    if (change == "source") bad$profile$physical_source_identities$history_soil <- digest::digest("other-source", algo = "sha256")
    if (change == "view") bad$profile$origin_information_view$identity_sha256 <- digest::digest("other-view", algo = "sha256")
    if (change == "eligibility") bad$profile$source_eligibility_masks$history_soil[1] <- TRUE
    if (change == "response_mask") {
      bad$history$gauge_cms[1] <- NA_real_; bad$history$gauge_observed[1] <- FALSE
    }
    if (change == "training") bad$history$ppt_mm[4] <- bad$history$ppt_mm[4] + 20
    if (change == "carry") bad$carry$ppt_mm[1] <- bad$carry$ppt_mm[1] + 1
    testthat::expect_error(preflight_prepare(bad), "dependency identity differs", info = change)
  }
  later <- preflight_fixture("2021-01-23")
  later$profile$expected_dependency_identity_sha256 <- original$feature_preflight$dependency_identity_sha256
  testthat::expect_error(preflight_prepare(later), "dependency identity differs")
  wrong_origin <- x; wrong_origin$profile$origin_information_view$origin <- "1993-02-04"
  testthat::expect_error(preflight_prepare(wrong_origin), "Origin information view")
  wrong_mask <- x; wrong_mask$profile$source_eligibility_masks$history_soil <- FALSE
  testthat::expect_error(preflight_prepare(wrong_mask), "wrong calendar")
})

testthat::test_that("the declared configuration must remain SHA-bound and cannot widen scope", {
  x <- preflight_fixture()
  bad <- x; bad$profile$envelope$sha256 <- paste(rep("0", 64), collapse = "")
  testthat::expect_error(preflight_prepare(bad), "file identity changed")
  expanded <- tempfile(fileext = ".json")
  on.exit(unlink(expanded), add = TRUE)
  doc <- jsonlite::read_json(x$profile$envelope$path, simplifyVector = TRUE)
  doc$antecedent_days_maximum <- 29L
  jsonlite::write_json(doc, expanded, auto_unbox = TRUE, null = "null")
  bad <- x; bad$profile$envelope <- list(path = expanded, sha256 = digest::digest(file = expanded, algo = "sha256"))
  testthat::expect_error(preflight_prepare(bad), "widened feature dependency envelope")
})

testthat::test_that("all nine mappings retain the preflight binding and reject stale serialized metadata", {
  x <- preflight_fixture(); view <- preflight_prepare(x)
  products <- shared_inputs_attach_products_v2(view, x$nwm, x$glofas)
  direct <- list(enabled = TRUE, feature_names = colnames(view$features$X_history),
    prior_variance = 1, discount = .999) # Fixture settings, not scientific selections.
  for (variant in names(view$routes)) {
    mapped <- shared_model_inputs(view, products, variant, direct, repo_root = preflight_repo)
    testthat::expect_identical(mapped$binding$feature_dependency_identity_sha256,
      view$feature_preflight$dependency_identity_sha256)
    testthat::expect_false(mapped$binding$production_fitting_authorized)
  }
  for (change in c("mask", "receipt", "missing", "raw", "route", "carry")) {
    bad <- view
    if (change == "mask") bad$feature_preflight$profile$source_eligibility_masks$history_soil[1] <- TRUE
    if (change == "receipt") bad$feature_preflight$dependency_identity_sha256 <- paste(rep("0", 64), collapse = "")
    if (change == "missing") bad$feature_preflight <- NULL
    if (change == "raw") bad$physical$history$ppt_mm[1] <- 100
    if (change == "route") bad$routes[[1]]$feature_dependency_identity_sha256 <- "stale"
    if (change == "carry") bad$feature_preflight$carry_in$ppt_mm[1] <- 100
    testthat::expect_error(shared_inputs_attach_products_v2(bad, x$nwm, x$glofas), "feature preflight|feature dependency", info = change)
  }
})

testthat::test_that("contemporaneous-only preparation has no artificial carry-in requirement", {
  x <- preflight_fixture(); profile <- x$profile
  profile$carry_in_source_identity_sha256 <- profile$carry_in_eligible <- NULL
  view <- shared_inputs_prepare_mean_v3(x$history, x$summary, x$origin,
    synthetic_fixture = TRUE, feature_preflight = profile)
  testthat::expect_null(view$feature_preflight$carry_in)
  testthat::expect_identical(view$features$feature_spec$columns, c("PPT", "SOIL"))
  testthat::expect_null(view$feature_preflight$dependency$carry_in_source_identity_sha256)
})

testthat::test_that("v2 envelope admits interaction alone without adding a lag dependency", {
  x <- preflight_fixture();profile <- x$profile
  path <- file.path(preflight_repo,'config/weather_feature_dependency_envelope_20261218.json')
  profile$envelope <- list(path=path,sha256=digest::digest(file=path,algo='sha256'))
  profile$carry_in_source_identity_sha256 <- profile$carry_in_eligible <- NULL
  view <- shared_inputs_prepare_mean_v3(x$history,x$summary,x$origin,
    recipe='ppt_soil_interaction',synthetic_fixture=TRUE,feature_preflight=profile)
  testthat::expect_identical(view$features$feature_spec$columns,c('PPT','SOIL','PPT_x_SOIL'))
  testthat::expect_null(view$feature_preflight$carry_in)
  testthat::expect_false(view$fitting_authorized)
  profile$envelope <- x$profile$envelope
  testthat::expect_error(shared_inputs_prepare_mean_v3(x$history,x$summary,x$origin,
    recipe='ppt_soil_interaction',synthetic_fixture=TRUE,feature_preflight=profile),'recipe')
})
