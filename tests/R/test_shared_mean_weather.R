source(testthat::test_path("..", "..", "R/calibration/shared_inputs_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_product_forecasts_v2.R"))
source(testthat::test_path("..", "..", "R/calibration/shared_model_inputs.R"))

mean_weather_fixture <- function() {
  origin <- as.Date("1993-01-05")
  history <- data.frame(date = as.character(origin - 4:0), ppt_mm = as.numeric(1:5),
    soil_m3_m3 = .1 + (1:5)/100, gauge_cms = as.numeric(1:5), nwm_cms = as.numeric(2:6),
    glofas_cms = as.numeric(3:7), gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  members <- expand.grid(member = 0:30, forecast_day = 1:28)
  target <- origin + members$forecast_day
  members$study_origin <- as.character(origin); members$weather_issue_date <- as.character(origin-1)
  members$weather_cycle_hour_utc <- 0L; members$target_date <- as.character(target)
  members$precip_mm <- members$forecast_day + members$member/100
  members$soil_m3_m3 <- .2 + members$member/1000
  members$interval_start_utc <- paste0(target, "T00:00:00Z")
  members$interval_end_utc <- paste0(target+1, "T00:00:00Z")
  members$native_precip_intervals <- members$native_soil_samples <- 4L
  members$first_native_endpoint_hours <- 24L*(members$forecast_day+1L)+6L
  members$last_native_endpoint_hours <- 24L*(members$forecast_day+2L)
  members$soil_daily_statistic <- "six_hour_right_endpoint_mean"
  members$time_contract <- "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h"
  physical <- shared_inputs_v2_weather(members, origin)$physical_means
  spec <- shared_mean_weather_v3_specification()
  days <- members[members$member == 0L, setdiff(names(members), "member")]
  days$precip_mm <- physical$ppt_mm; days$soil_m3_m3 <- physical$soil_m3_m3
  days$time_contract <- spec$time_contract
  days$precip_numerical_bound_mm <- .01; days$soil_numerical_bound_m3_m3 <- .001
  days <- days[, spec$daily_columns]; rownames(days) <- NULL
  native <- expand.grid(day = 1:28, endpoint = 1:4, variable = c("SOILW", "APCP"),
    role = c("provider_perturbed_mean", "control"), stringsAsFactors = FALSE)
  native$target_date <- as.character(origin+native$day)
  native$lead_hours <- 24L*(native$day+1L)+6L*native$endpoint
  native$native_perturbed_count <- 30L
  native$message_sha256 <- vapply(seq_len(nrow(native)), function(i)
    digest::digest(paste(native$target_date[i], native$lead_hours[i], native$variable[i], native$role[i]),
      algo = "sha256"), "")
  hash <- function(x) digest::digest(x, algo = "sha256")
  summary <- list(schema_version = 1L, kind = spec$kind, definition = spec$definition,
    precision = list(kind = spec$precision_kind, bound_reference = spec$bound_reference,
      rule_sha256 = hash("synthetic-precision-rule"), assumptions = "Synthetic numerical envelope only"),
    provenance = list(source_inventory_sha256 = hash("synthetic-inventory"),
      native_qualification_sha256 = hash("synthetic-native-receipt"), fixed_point_sha256 = hash("synthetic-point"),
      native_fields = native[, spec$native_columns]), days = days)
  products <- function(days, numbers) {
    value <- data.frame(target_date = as.character(origin+seq_len(days)))
    for (member in numbers) value[[sprintf("member_%02d", member)]] <- seq_len(days)*(member+1)^2
    value
  }
  list(origin = as.character(origin), history = history, members = members, summary = summary,
    nwm = products(8L, 1:7), glofas = products(28L, 0:50))
}

prepare_mean_fixture <- function(x, ...) shared_inputs_prepare_mean_v3(
  x$history, x$summary, x$origin, synthetic_fixture = TRUE, ...)

testthat::test_that("typed scalar route preserves the normalized design without inventing members", {
  x <- mean_weather_fixture()
  mean <- prepare_mean_fixture(x, recipe = "ppt_soil_antecedent_interaction", initial_lag = "zero_before_start")
  legacy <- shared_inputs_prepare_v2(x$history, x$members, x$origin,
    recipe = "ppt_soil_antecedent_interaction", initial_lag = "zero_before_start", synthetic_fixture = TRUE)
  testthat::expect_identical(mean$features, legacy$features)
  testthat::expect_identical(mean$observations, legacy$observations)
  testthat::expect_identical(mean$calendar, legacy$calendar)
  testthat::expect_null(mean$physical$weather_daily_members)
  testthat::expect_equal(nrow(mean$physical$weather_daily_summary), 28L)
  testthat::expect_equal(nrow(mean$weather_representation$provenance$native_fields), 448L)
  testthat::expect_false(mean$weather_representation$member_paths_available)
  testthat::expect_false(mean$weather_representation$ensemble_spread_available)
  testthat::expect_false(mean$weather_representation$actual_all30_participation_proven)
  testthat::expect_false(mean$weather_representation$source_adopted)
  testthat::expect_false(mean$fit_inputs_ready)
  testthat::expect_false(mean$fitting_authorized)
  testthat::expect_false(mean$source_contract$publication_availability_qualified)
  testthat::expect_identical(shared_inputs_mean_identity_v3(mean), mean$weather_representation_identity_sha256)
  testthat::expect_false("weather_representation" %in% names(legacy))
})

testthat::test_that("all nine actual input mappings retain common features, provenance and direct regression", {
  x <- mean_weather_fixture()
  view <- prepare_mean_fixture(x)
  products <- shared_inputs_attach_products_v2(view, x$nwm, x$glofas)
  direct <- list(enabled = TRUE, feature_names = colnames(view$features$X_history),
    prior_variance = 1, discount = 1-1e-10)
  repo <- normalizePath(testthat::test_path("..", ".."))
  bindings <- lapply(names(view$routes), function(variant) {
    mapped <- shared_model_inputs(view, products, variant, direct, repo_root = repo)
    testthat::expect_identical(mapped$X, view$features$X_history)
    testthat::expect_identical(mapped$X_future, view$features$X_future)
    testthat::expect_identical(mapped$X_direct_hist, view$features$X_history)
    testthat::expect_identical(mapped$X_direct_future, view$features$X_future)
    testthat::expect_identical(mapped$binding$weather_representation_identity_sha256,
      view$weather_representation_identity_sha256)
    testthat::expect_true(mapped$direct_regression$forecast_direct_active)
    testthat::expect_identical(mapped$forecast$K_vec, c(nws = 8L, glofas = 28L))
    testthat::expect_false(mapped$binding$source_editions_qualified)
    testthat::expect_false(mapped$binding$production_fitting_authorized)
    if (grepl("-M-T0$", variant)) testthat::expect_identical(
      view$routes[[variant]]$required_transfer_policy, "retain_through_T_remove_from_T_plus_1")
    mapped$binding
  })
  testthat::expect_length(bindings, 9L)
  testthat::expect_identical(products$scales$weather_mean_order, view$source_contract$weather_mean_order)
  testthat::expect_identical(products$scales$discharge_mean_order, "log1p_each_issued_member_then_arithmetic_mean")
  testthat::expect_equal(dim(products$products$nwm$physical_members_cms), c(8L, 7L))
  testthat::expect_equal(dim(products$products$glofas$physical_members_cms), c(28L, 51L))
})

testthat::test_that("physical averaging precedes transforms and future changes cannot alter historical scaling", {
  x <- mean_weather_fixture()
  a <- prepare_mean_fixture(x, recipe = "ppt_soil_antecedent_interaction", initial_lag = "zero_before_start",
    precip_transform = "log1p")
  raw <- a$features$raw_future
  testthat::expect_equal(unname(raw[1, "PPT"]), log1p(x$summary$days$precip_mm[1]))
  testthat::expect_equal(unname(raw[1, "PPT_x_SOIL"]), log1p(x$summary$days$precip_mm[1]) * x$summary$days$soil_m3_m3[1])
  x$summary$days$precip_mm <- 100*x$summary$days$precip_mm
  b <- prepare_mean_fixture(x, recipe = "ppt_soil_antecedent_interaction", initial_lag = "zero_before_start",
    precip_transform = "log1p")
  testthat::expect_identical(a$features$X_history, b$features$X_history)
  testthat::expect_identical(a$features$feature_spec$center, b$features$feature_spec$center)
  testthat::expect_false(identical(a$weather_representation_identity_sha256, b$weather_representation_identity_sha256))
})

testthat::test_that("ordering is canonical while precision and source changes retain distinct identities", {
  x <- mean_weather_fixture(); a <- prepare_mean_fixture(x)
  x$summary$days <- x$summary$days[28:1, rev(names(x$summary$days))]
  refs <- x$summary$provenance$native_fields
  x$summary$provenance$native_fields <- refs[rev(seq_len(nrow(refs))), rev(names(refs))]
  b <- prepare_mean_fixture(x)
  testthat::expect_identical(a, b)
  x$summary$precision$assumptions <- "Different declared numerical assumption"
  c <- prepare_mean_fixture(x)
  testthat::expect_identical(c$features, b$features)
  testthat::expect_false(identical(c$weather_representation_identity_sha256, b$weather_representation_identity_sha256))
})

for (case in c("members_instead", "readiness_claim", "wrong_schema", "drop_control", "wrong_count", "wrong_formula",
               "predictive_uncertainty", "wrong_reference", "missing_precision", "bad_evidence_hash", "missing_day",
               "duplicate_day", "wrong_issue", "wrong_cycle", "wrong_contract", "wrong_endpoint", "wrong_interval",
               "wrong_operator", "negative_precip", "missing_value", "soil_range", "negative_bound", "infinite_bound",
               "missing_native", "duplicate_native", "wrong_native_role", "wrong_native_count", "wrong_native_variable",
               "wrong_native_lead", "duplicate_native_hash")) {
  local({
    failure <- case
    testthat::test_that(paste("invalid typed mean contract is refused:", failure), {
      x <- mean_weather_fixture(); s <- x$summary
      if (failure == "members_instead") s <- x$members
      if (failure == "readiness_claim") s$source_adopted <- TRUE
      if (failure == "wrong_schema") s$schema_version <- 2L
      if (failure == "drop_control") s$definition$control_included <- FALSE
      if (failure == "wrong_count") s$definition$provider_mean_perturbed_count <- 31L
      if (failure == "wrong_formula") s$definition$formula <- "provider_mean"
      if (failure == "predictive_uncertainty") s$precision$kind <- "predictive_variance"
      if (failure == "wrong_reference") s$precision$bound_reference <- "posterior_parameter_interval"
      if (failure == "missing_precision") s$precision$rule_sha256 <- NULL
      if (failure == "bad_evidence_hash") s$provenance$fixed_point_sha256 <- "unqualified"
      if (failure == "missing_day") s$days <- s$days[-1, ]
      if (failure == "duplicate_day") s$days$forecast_day[1] <- 2L
      if (failure == "wrong_issue") s$days$weather_issue_date[1] <- x$origin
      if (failure == "wrong_cycle") s$days$weather_cycle_hour_utc[1] <- 12L
      if (failure == "wrong_contract") s$days$time_contract[1] <- "legacy_same_day"
      if (failure == "wrong_endpoint") s$days$last_native_endpoint_hours[28] <- 696L
      if (failure == "wrong_interval") s$days$interval_end_utc[1] <- s$days$interval_start_utc[1]
      if (failure == "wrong_operator") s$days$soil_daily_statistic[1] <- "continuous_daily_mean"
      if (failure == "negative_precip") s$days$precip_mm[1] <- -1
      if (failure == "missing_value") s$days$precip_mm[1] <- NA_real_
      if (failure == "soil_range") s$days$soil_m3_m3[1] <- 1.1
      if (failure == "negative_bound") s$days$precip_numerical_bound_mm[1] <- -1
      if (failure == "infinite_bound") s$days$soil_numerical_bound_m3_m3[1] <- Inf
      if (failure == "missing_native") s$provenance$native_fields <- s$provenance$native_fields[-1, ]
      if (failure == "duplicate_native") s$provenance$native_fields[1, ] <- s$provenance$native_fields[2, ]
      if (failure == "wrong_native_role") s$provenance$native_fields$role[1] <- "individual_member"
      if (failure == "wrong_native_count") s$provenance$native_fields$native_perturbed_count[1] <- 29L
      if (failure == "wrong_native_variable") s$provenance$native_fields$variable[1] <- "TMP"
      if (failure == "wrong_native_lead") s$provenance$native_fields$lead_hours[1] <- 48L
      if (failure == "duplicate_native_hash") s$provenance$native_fields$message_sha256[1] <- s$provenance$native_fields$message_sha256[2]
      x$summary <- s
      testthat::expect_error(prepare_mean_fixture(x))
    })
  })
}

testthat::test_that("existing member reader rejects scalar summaries and still requires all31 members", {
  x <- mean_weather_fixture()
  testthat::expect_error(shared_inputs_prepare_v2(x$history, x$summary$days, x$origin, synthetic_fixture = TRUE))
  x$members <- x$members[-1, ]
  testthat::expect_error(shared_inputs_prepare_v2(x$history, x$members, x$origin, synthetic_fixture = TRUE), "868")
})

testthat::test_that("post-preparation changes and missing scalar identity cannot enter product/model mappings", {
  x <- mean_weather_fixture(); view <- prepare_mean_fixture(x)
  for (change in c("summary", "provenance", "missing_metadata", "claimed_members", "claimed_source")) {
    bad <- view
    if (change == "summary") bad$physical$weather_daily_summary$precip_mm[1] <- 100
    if (change == "provenance") bad$weather_representation$precision$assumptions <- "Changed"
    if (change == "missing_metadata") bad$weather_representation <- NULL
    if (change == "claimed_members") bad$source_contract$weather_member_paths_available <- TRUE
    if (change == "claimed_source") bad$source_contract$publication_availability_qualified <- TRUE
    testthat::expect_error(shared_inputs_attach_products_v2(bad, x$nwm, x$glofas))
  }
  products <- shared_inputs_attach_products_v2(view, x$nwm, x$glofas)
  products$weather_representation_identity_sha256 <- paste(rep("0", 64), collapse = "")
  direct <- list(enabled = TRUE, feature_names = c("PPT", "SOIL"), prior_variance = 1, discount = .999)
  testthat::expect_error(shared_model_inputs(view, products, "N-M-T0", direct,
    repo_root = normalizePath(testthat::test_path("..", ".."))), "representation identity")
})

testthat::test_that("response gaps preserve state calendars without supplying missing weather", {
  x <- mean_weather_fixture(); x$history$gauge_cms[5] <- NA_real_; x$history$gauge_observed[5] <- FALSE
  a <- prepare_mean_fixture(x)
  testthat::expect_identical(a$calendar$state_endpoint, x$origin)
  testthat::expect_false(a$observations$observed[5, "gauge"])
  x$history$ppt_mm[5] <- NA_real_
  testthat::expect_error(prepare_mean_fixture(x), "finite physical weather")
})

testthat::test_that("the standalone mapper needs no global weather helper for serialized views", {
  x <- mean_weather_fixture()
  scalar <- prepare_mean_fixture(x)
  legacy <- shared_inputs_prepare_v2(x$history, x$members, x$origin, synthetic_fixture = TRUE)
  repo <- normalizePath(testthat::test_path("..", ".."))
  owner <- new.env(parent = baseenv())
  sys.source(file.path(repo, "R/calibration/shared_model_inputs.R"), envir = owner)
  testthat::expect_false(exists("shared_inputs_mean_identity_v3", envir = owner, inherits = TRUE))
  direct <- list(enabled = TRUE, feature_names = c("PPT", "SOIL"), prior_variance = 1, discount = .999)
  for (view in list(legacy, scalar)) {
    products <- shared_inputs_attach_products_v2(view, x$nwm, x$glofas)
    restored <- unserialize(serialize(list(view = view, products = products), NULL))
    for (variant in names(view$routes)) {
      actual <- owner$shared_model_inputs(restored$view, restored$products, variant, direct, repo_root = repo)
      expected <- shared_model_inputs(view, products, variant, direct, repo_root = repo)
      testthat::expect_identical(actual, expected)
    }
  }
  testthat::expect_false(exists("shared_inputs_mean_identity_v3", envir = owner, inherits = TRUE))
})
