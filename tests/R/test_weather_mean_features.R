source(testthat::test_path("..", "..", "scripts", "audit_weather_mean_features.R"))
wmf_test_repo <- normalizePath(testthat::test_path("..", ".."))
wmf_test_builder <- wmf_load_builder(wmf_test_repo)$build

wmf_fixture <- function(constant = FALSE) {
  dates <- as.Date("2010-01-01") + 0:79
  h <- data.frame(date = as.character(dates), ppt_mm = if (constant) rep(0, 80) else
    1 + abs(3 * sin(seq_along(dates) / 7)), soil_m3_m3 = if (constant) rep(.2, 80) else
      .2 + .02 * cos(seq_along(dates) / 4))
  f <- data.frame(date = as.character(tail(dates, 1L) + 1:28),
    ppt_mm = c(0, 1e-12, 1e-6, 1, 3, 30, rep(2, 22)),
    soil_m3_m3 = .2 + (1:28) / 1000)
  c <- f
  c$ppt_mm <- pmax(0, f$ppt_mm + rep(c(.01, -.01), 14))
  c$soil_m3_m3 <- f$soil_m3_m3 + rep(c(-.0001, .0001), 14)
  c$ppt_bound <- .02; c$soil_bound <- .0002
  list(h = h, f = f, c = c)
}

testthat::test_that("actual builder matches independent calendar, transform, interaction and historical scaling", {
  x <- wmf_fixture()
  actual <- wmf_compare_complete(x$h, x$f, x$c, wmf_test_builder)
  testthat::expect_length(actual$specifications, 18L)
  testthat::expect_true(all(vapply(actual$specifications, function(z) z$independent_builder_pass, logical(1))))
  testthat::expect_true(all(actual$comparisons$within_strict_bound))
  testthat::expect_setequal(unique(actual$comparisons$feature), c("PPT", "SOIL", "PPT_antecedent3", "PPT_x_SOIL"))
})

testthat::test_that("numeric-day scalar lookup matches the original Date lookup across a leap year", {
  dates <- as.Date("2011-07-01") + 0:427
  numeric_days <- as.numeric(dates)
  testthat::expect_true("2012-02-29" %in% as.character(dates))
  for (lag in c(1L, 3L, 7L)) {
    original <- vapply(seq_along(dates), function(i) match(dates[i] - lag, dates), integer(1))
    optimized <- vapply(seq_along(numeric_days), function(i)
      match(numeric_days[i] - lag, numeric_days), integer(1))
    testthat::expect_identical(optimized, original)
  }
})

testthat::test_that("a sparse candidate remains pointwise and never enters the production candidate builder", {
  x <- wmf_fixture(); calls <- 0L
  builder <- function(...) { calls <<- calls + 1L; wmf_test_builder(...) }
  out <- wmf_audit(x$f, x$c[c(1, 4, 14, 15, 20, 28), ], x$h, builder)
  testthat::expect_false(out$complete_candidate_calendar)
  testthat::expect_false(out$sparse_candidate_filled)
  testthat::expect_false(out$real_complete_production_design_assessed)
  testthat::expect_null(out$complete_design)
  testthat::expect_identical(out$antecedents, "NOT_ASSESSED")
  testthat::expect_length(out$complete_reference_builder_verification, 18L)
  testthat::expect_identical(calls, 36L) # Reference self-check only, two identical reference calls per spec.
  testthat::expect_equal(nrow(out$pointwise), 36L)
})

testthat::test_that("complete real-style designs remain diagnostic with no equivalence or fit claim", {
  x <- wmf_fixture(); out <- wmf_audit(x$f, x$c, x$h, wmf_test_builder)
  testthat::expect_true(out$real_complete_production_design_assessed)
  testthat::expect_false(out$historical_scaling$authoritative)
  testthat::expect_identical(out$historical_scaling$final_scaled_acceptance, "PENDING_ELIGIBLE_HISTORY")
  testthat::expect_identical(out$practical_equivalence, "UNDECIDED_NO_INDEPENDENT_EFFECT_BUDGET")
  testthat::expect_false(out$fit_inputs_ready)
  testthat::expect_identical(out$model_fits_started, 0L)
})

testthat::test_that("log bounds handle exact zero, small values and both signs without an arbitrary offset", {
  p <- c(0, 1e-15, 1e-8, .1, 1, 100)
  b <- c(.1, 1e-10, 1e-7, .02, .2, 2)
  bound <- wmf_log_bound(p, b)
  for (direction in c(-1, 1)) {
    candidate <- pmax(0, p + direction * b * .999)
    testthat::expect_true(all(abs(log1p(candidate) - log1p(p)) <= bound))
  }
  testthat::expect_identical(wmf_log_bound(0, .1), log1p(.1))
  testthat::expect_identical(wmf_log_bound(0, 0), 0)
  testthat::expect_error(wmf_log_bound(-1, .1), "Invalid")
})

testthat::test_that("product bounds contain opposing errors and transform before the interaction", {
  x <- wmf_fixture(); out <- wmf_pointwise(x$f, x$c)
  selected <- out$feature == "PPT_x_SOIL" & out$transform == "log1p"
  testthat::expect_equal(out$reference[selected], log1p(x$f$ppt_mm) * x$f$soil_m3_m3)
  testthat::expect_equal(out$candidate[selected], log1p(x$c$ppt_mm) * x$c$soil_m3_m3)
  testthat::expect_true(all(out$within_strict_bound))
  testthat::expect_gt(out$strict_bound[selected][1L], 0)
})

testthat::test_that("antecedents exclude today, average physically before log, and propagate only forecast errors", {
  x <- wmf_fixture()
  b <- wmf_raw_future_bounds(x$h, x$f, x$c, "ppt_soil_antecedent", 3L, "identity")
  testthat::expect_equal(b[1:4, "PPT_antecedent3"], c(0, .02/3, .04/3, .02))
  design <- wmf_independent_design(x$h, x$f, "ppt_soil_antecedent", 3L, "log1p", "none")
  testthat::expect_equal(unname(design$raw_future[1L, "PPT_antecedent3"]), log1p(mean(tail(x$h$ppt_mm, 3))))
  testthat::expect_false(isTRUE(all.equal(design$raw_future[1L, "PPT_antecedent3"], mean(log1p(tail(x$h$ppt_mm, 3))))))
})

testthat::test_that("future mutations cannot change center or historical scales", {
  x <- wmf_fixture()
  args <- list(history = x$h, origin = tail(x$h$date, 1), recipe = "ppt_soil_antecedent_interaction",
    initial_lag = "zero_before_start", history_start = x$h$date[1], precip_transform = "log1p")
  before <- do.call(wmf_test_builder, c(args, list(forecast = x$f)))
  changed <- x$f; changed$ppt_mm <- changed$ppt_mm * 100 + 100
  after <- do.call(wmf_test_builder, c(args, list(forecast = changed)))
  testthat::expect_identical(before$feature_spec$center, after$feature_spec$center)
  testthat::expect_identical(before$feature_spec$spread, after$feature_spec$spread)
  testthat::expect_identical(before$X_history, after$X_history)
})

testthat::test_that("constant and near-constant scales are explicit conventions, not declarations of small effect", {
  x <- wmf_fixture(TRUE)
  out <- wmf_compare_complete(x$h, x$f, x$c, wmf_test_builder)
  z <- Filter(function(z) z$recipe == "ppt_soil" && z$transform == "identity" && z$scaling == "zscore", out$specifications)[[1]]
  testthat::expect_setequal(z$constant_features, c("PPT", "SOIL"))
  testthat::expect_equal(unlist(z$spread), c(PPT = 1, SOIL = 1))
  x$h$ppt_mm <- 1 + seq_len(nrow(x$h)) * 1e-8
  out <- wmf_compare_complete(x$h, x$f, x$c, wmf_test_builder)
  scaled <- out$comparisons[out$comparisons$feature == "PPT" & out$comparisons$scaling == "sd", ]
  testthat::expect_gt(max(scaled$absolute_difference), 1000)
  testthat::expect_true(all(scaled$within_strict_bound))
})

testthat::test_that("binary64 diagnostic allowance never rescues a strict-bound failure", {
  x <- wmf_feature_check(1, 1 + 4 * .Machine$double.eps, 0, 100L)
  testthat::expect_false(x$within_strict_bound)
  testthat::expect_true(x$numerical_borderline_hold)
  testthat::expect_identical(x$status, "numerical_borderline_hold")
  x <- wmf_fixture(); x$c$ppt_bound <- 0
  out <- wmf_audit(x$f, x$c)
  testthat::expect_identical(out$status, "strict_predictor_hold")
})

testthat::test_that("gaps, duplicates, invalid support and sparse complete calls are refused", {
  x <- wmf_fixture()
  testthat::expect_error(wmf_compare_complete(x$h, x$f, x$c[-1, ], wmf_test_builder), "sparse filling")
  wrong <- x$c; wrong$date[2] <- wrong$date[1]
  testthat::expect_error(wmf_audit(x$f, wrong), "duplicate")
  wrong <- x$c; wrong$soil_m3_m3[1] <- 2
  testthat::expect_error(wmf_audit(x$f, wrong), "physical")
  wrong <- x$c; wrong$ppt_bound[1] <- -1
  testthat::expect_error(wmf_audit(x$f, wrong), "bounds")
  testthat::expect_error(wmf_raw_future_bounds(x$h[-80, ], x$f, x$c, "ppt_soil_antecedent", 3L, "identity"), "boundary")
})

testthat::test_that("weather-only history parses no response data and trims real diagnostics to 2010", {
  path <- tempfile(fileext = ".csv"); on.exit(unlink(path), add = TRUE)
  writeLines(c("date,ppt_mm,soil_m3_m3,gauge_cms,nwm_cms", "2009-12-31,8,.2,not_numeric,not_numeric",
    "2010-01-01,1,.2,not_numeric,not_numeric", "2010-01-02,2,.3,not_numeric,not_numeric"), path)
  out <- wmf_read_weather_history(path, "2010-01-02")
  testthat::expect_identical(names(out), c("date", "ppt_mm", "soil_m3_m3"))
  testthat::expect_identical(out$date, c("2010-01-01", "2010-01-02"))
  testthat::expect_error(wmf_read_weather_history(path, "2010-01-02", "2009-12-31"), "before 2010")
})

testthat::test_that("source identities and immutable output guards refuse altered inputs", {
  path <- tempfile(); on.exit(unlink(path), add = TRUE)
  writeLines("first", path); identity <- wmf_identity(path)
  testthat::expect_identical(wmf_check_identity(identity), identity)
  writeLines("other", path)
  testthat::expect_error(wmf_check_identity(identity), "changed")
  testthat::expect_error(wmf_main(c("--spec", "absent", "--output", path)), "already exists")
})

testthat::test_that("daily parser rejects failed endpoints and unknown or duplicate variables", {
  x <- wmf_fixture(); day <- x$f$date[1]
  row <- function(v) list(target_day = day, variable = v, candidate_mean31 = .2, cached_mean31 = .2,
    strict_absolute_bound31 = .01, all_endpoints_strict_pass = TRUE,
    daily_strict_pass = TRUE, strict_qualified_conditionally = TRUE)
  path <- tempfile(fileext = ".json"); on.exit(unlink(path), add = TRUE)
  doc <- list(status = "strict_conditional_pass", kind = "fixture", daily_comparisons = list(row("APCP"), row("SOILW")))
  save <- function() jsonlite::write_json(doc, path, auto_unbox = TRUE)
  save(); testthat::expect_equal(nrow(wmf_read_candidate(path)$values), 1L)
  doc$daily_comparisons[[1]]$all_endpoints_strict_pass <- FALSE
  save(); testthat::expect_error(wmf_read_candidate(path), "upstream strict")
  doc$daily_comparisons[[1]] <- row("OTHER")
  save(); testthat::expect_error(wmf_read_candidate(path), "Unsupported")
  doc$daily_comparisons[[1]] <- row("SOILW")
  save(); testthat::expect_error(wmf_read_candidate(path), "Missing or duplicated")
})

testthat::test_that("bound CLI performs a complete synthetic audit and preserves immutable outputs", {
  x <- wmf_fixture(); directory <- tempfile("wmf-cli-"); dir.create(directory)
  on.exit(unlink(directory, recursive = TRUE), add = TRUE)
  reference_path <- file.path(directory, "reference.csv")
  history_path <- file.path(directory, "history.csv")
  analysis_path <- file.path(directory, "analysis.json")
  utils::write.csv(x$f, reference_path, row.names = FALSE)
  utils::write.csv(x$h, history_path, row.names = FALSE)
  rows <- list(); cursor <- 0L
  for (i in seq_len(nrow(x$f))) for (variable in c("APCP", "SOILW")) {
    column <- if (variable == "APCP") "ppt_mm" else "soil_m3_m3"
    bound <- if (variable == "APCP") "ppt_bound" else "soil_bound"
    cursor <- cursor + 1L
    rows[[cursor]] <- list(target_day = x$f$date[i], variable = variable,
      candidate_mean31 = x$c[[column]][i], cached_mean31 = x$f[[column]][i],
      strict_absolute_bound31 = x$c[[bound]][i], all_endpoints_strict_pass = TRUE,
      daily_strict_pass = TRUE, strict_qualified_conditionally = TRUE)
  }
  jsonlite::write_json(list(status = "strict_conditional_pass", kind = "synthetic_fixture",
    daily_comparisons = rows), analysis_path, auto_unbox = TRUE, digits = 17)
  spec <- list(kind = "weather_mean_feature_audit_spec", diagnostic_start = "2010-01-01",
    origin = tail(x$h$date, 1L), repo_root = wmf_test_repo,
    builder = wmf_load_builder(wmf_test_repo)$identity,
    inputs = list(reference = wmf_identity(reference_path), candidate_analysis = wmf_identity(analysis_path),
      history = wmf_identity(history_path)))
  spec_path <- file.path(directory, "spec.json"); output_path <- file.path(directory, "result.json")
  jsonlite::write_json(spec, spec_path, auto_unbox = TRUE, digits = 17)
  testthat::expect_output(result <- wmf_main(c("--spec", spec_path, "--output", output_path)), "model fits: 0")
  stored <- jsonlite::read_json(output_path, simplifyVector = FALSE)
  testthat::expect_true(stored$complete_candidate_calendar)
  testthat::expect_equal(length(stored$complete_design$specifications), 18L)
  testthat::expect_false(stored$historical_scaling$authoritative)
  testthat::expect_false(stored$response_columns_parsed)
  testthat::expect_error(wmf_main(c("--spec", spec_path, "--output", output_path)), "already exists")
})
