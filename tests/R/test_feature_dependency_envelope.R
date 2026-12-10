# Structural feature/carry-in checks only: no data acquisition or model fit.
library(testthat)
library(jsonlite)
repo_root <- if (file.exists("R/calibration/input_contract.R")) normalizePath(".") else normalizePath("../..")
source(file.path(repo_root, "R/calibration/input_contract.R"))
envelope <- fromJSON(file.path(repo_root, "config/weather_feature_dependency_envelope_20261209.json"))

test_that("the preparation envelope leaves scientific settings unselected", {
  expect_identical(envelope$kind, "weather_feature_preparation_envelope")
  expect_identical(envelope$history_start, "1993-01-01")
  expect_identical(envelope$antecedent_timing, "preceding_days_excluding_current")
  expect_identical(envelope$initial_feature_policy, "carry_in")
  expect_false(envelope$source_adopted)
  expect_false(envelope$fitting_authorized)
  expect_false(envelope$carry_in_source_and_publication_qualified)
  expect_null(envelope$selected_scientific_recipe)
  expect_null(envelope$selected_scientific_antecedent_days)
  start <- as.Date(envelope$history_start)
  expect_identical(as.character(start - envelope$antecedent_days_maximum),
    envelope$maximum_precipitation_carry_in_start)
  expect_identical(as.character(start - 1), envelope$maximum_precipitation_carry_in_end)
})

start <- as.Date("1993-01-01")
origin <- as.Date("1993-02-05")
physical <- function(dates) data.frame(date = as.character(dates),
  ppt_mm = as.numeric(dates - (start - 100)) / 7,
  soil_m3_m3 = 0.2 + as.numeric(dates - start) / 10000)
history <- physical(seq(start, origin, by = "day"))
forecast <- physical(origin + seq_len(28))
carry <- physical(seq(start - 28, start - 1, by = "day"))[, c("date", "ppt_mm")]

test_that("every declared operator uses exactly its preceding physical support", {
  for (a in seq_len(envelope$antecedent_days_maximum)) {
    selected <- tail(carry, a)
    for (recipe in envelope$recipes) for (trans in envelope$precipitation_transformations) {
      value <- calibration_build_features(history, forecast, as.character(origin),
        recipe = recipe, antecedent_days = a, scaling = "none", initial_lag = "carry_in",
        carry_in = selected, precip_transform = trans)
      transform <- if (trans == "identity") identity else log1p
      expect_equal(unname(value$raw_history[1, "PPT"]), transform(history$ppt_mm[1]))
      if (recipe != "ppt_soil") {
        expect_equal(unname(value$raw_history[1, paste0("PPT_antecedent", a)]), transform(mean(selected$ppt_mm)))
        physical_before_first_forecast <- tail(history$ppt_mm, a)
        expect_equal(unname(value$raw_future[1, paste0("PPT_antecedent", a)]), transform(mean(physical_before_first_forecast)))
        changed <- history; changed$ppt_mm[1] <- changed$ppt_mm[1] + 100
        changed_value <- calibration_build_features(changed, forecast, as.character(origin),
          recipe = recipe, antecedent_days = a, scaling = "none", initial_lag = "carry_in",
          carry_in = selected, precip_transform = trans)
        expect_equal(changed_value$raw_history[1, paste0("PPT_antecedent", a)],
          value$raw_history[1, paste0("PPT_antecedent", a)])
      }
      if (recipe == "ppt_soil_antecedent_interaction")
        expect_equal(unname(value$raw_history[1, "PPT_x_SOIL"]), transform(history$ppt_mm[1]) * history$soil_m3_m3[1])
    }
  }
})

test_that("carry-in gaps and A-minus-one support cannot complete an A-day window", {
  expect_error(calibration_build_features(history, forecast, as.character(origin),
    recipe = "ppt_soil_antecedent", antecedent_days = 28, initial_lag = "carry_in",
    carry_in = carry[-1, ]), "exact preceding")
  bad <- carry; bad$date[1] <- as.character(start - 29)
  expect_error(calibration_build_features(history, forecast, as.character(origin),
    recipe = "ppt_soil_antecedent", antecedent_days = 28, initial_lag = "carry_in",
    carry_in = bad), "exact preceding")
})

test_that("all existing scaling methods fit only the declared historical view", {
  for (scale in envelope$scaling_methods) {
    value <- calibration_build_features(history, forecast, as.character(origin),
      recipe = "ppt_soil_antecedent_interaction", antecedent_days = 28,
      scaling = scale, initial_lag = "carry_in", carry_in = carry)
    changed <- forecast; changed$ppt_mm <- changed$ppt_mm + 1000
    other <- calibration_build_features(history, changed, as.character(origin),
      recipe = "ppt_soil_antecedent_interaction", antecedent_days = 28,
      scaling = scale, initial_lag = "carry_in", carry_in = carry)
    expect_identical(value$X_history, other$X_history)
    expect_identical(value$feature_spec$center, other$feature_spec$center)
    expect_identical(value$feature_spec$spread, other$feature_spec$spread)
    expect_identical(value$feature_spec$scaling_fit_end, as.character(origin))
  }
})
