repo <- normalizePath(testthat::test_path("..", ".."))
for (f in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R", "shared_model_inputs.R",
  "qualified_origin_inputs.R", "shared_gaussian_consumer.R")) source(file.path(repo, "R/calibration", f))
source(file.path(repo, "R/model_audit/shared_consumer_fixture.R"))
source(file.path(repo, "R/model_audit/no_fit_origin_fixture.R"))
profile <- function(id = "p") list(profile_id = id, provider_dataset_id = "explicit-provider-edition",
  native_field_id = "native-field", physical_status = "QUALIFIED", attribution_status = "QUALIFIED",
  numerical_edition_status = "QUALIFIED", publication_status = "UNKNOWN", complete_consumed_support = TRUE,
  accepted_for_model_inputs = FALSE)
view <- function() list(kind = "scoped_source_evidence_view_v1", schema_version = 1L,
  profiles = list(p = profile()), recipes = list(base = list(required_profile_ids = "p")),
  origin_roles = list(`2021-01-23` = "calibration"), accepted_for_model_inputs = FALSE, diagnostic_only = TRUE)
testthat::test_that("one held scientific fact cannot be promoted by technical support", {
  v <- view(); v$accepted_for_model_inputs <- TRUE; v$diagnostic_only <- FALSE
  v$profiles$p$accepted_for_model_inputs <- TRUE
  testthat::expect_false(qoi_source_disposition(v, "base", "2021-01-23")$scientific_flags_ready)
  for (field in c("physical_status", "attribution_status", "numerical_edition_status", "publication_status")) {
    good <- v; for (f in c("physical_status", "attribution_status", "numerical_edition_status", "publication_status")) good$profiles$p[[f]] <- "QUALIFIED"
    good$profiles$p[[field]] <- "UNKNOWN"
    testthat::expect_false(qoi_source_disposition(good, "base", "2021-01-23")$scientific_flags_ready)
  }
})
testthat::test_that("declared booleans alone require identity-bound scientific decisions", {
  v <- view(); v$accepted_for_model_inputs <- TRUE; v$diagnostic_only <- FALSE
  v$profiles$p$accepted_for_model_inputs <- TRUE; v$profiles$p$publication_status <- "QUALIFIED"
  testthat::expect_identical(qoi_source_disposition(v, "base", "2021-01-23")$status, "SCIENTIFIC_DECISIONS_REQUIRED")
  testthat::expect_error(qoi_validate_decisions(v, "base", "2021-01-23"), "Every consumed source")
})
testthat::test_that("bad source unions, origin roles and duplicate keys are refused", {
  v <- view(); v$recipes$base$required_profile_ids <- c("p", "missing")
  testthat::expect_error(qoi_source_disposition(v, "base", "2021-01-23"), "union")
  v <- view(); v$recipes$base$required_profile_ids <- c("p", "p")
  testthat::expect_error(qoi_source_disposition(v, "base", "2021-01-23"), "union")
  testthat::expect_error(qoi_source_disposition(view(), "unknown", "2021-01-23"), "recipe")
  testthat::expect_error(qoi_source_disposition(view(), "base", "2021-01-24"), "calendar")
  testthat::expect_error(qoi_source_disposition(view(), "base", "2021-02-30"), "ISO")
  testthat::expect_error(qoi_names(structure(list(1, 2), names = c("same", "same"))), "Duplicate")
})
testthat::test_that("source HOLD occurs before physical file access", {
  p <- tempfile(); jsonlite::write_json(view(), p, auto_unbox = TRUE)
  request <- list(kind = "qualified_origin_input_request_v1", schema_version = 1L,
    origin = "2021-01-23", source_recipe = "base", source_view = qoi_identity(p),
    assets = list(history = list(path = "/must-not-be-opened", bytes = 0, sha256 = "invalid")))
  testthat::expect_error(qoi_load_origin(request, repo), "HOLD_SOURCE_QUALIFICATION")
  request$source_view$sha256 <- paste(rep("0", 64), collapse = "")
  testthat::expect_error(qoi_load_origin(request, repo), "identity changed")
})
testthat::test_that("synthetic nine mappings retain masks, direct effects and input identity", {
  bundle <- qoi_fixture(repo); before <- serialize(bundle, NULL)
  set.seed(112); rng <- .Random.seed
  result <- qoi_map_nine(bundle, repo)
  testthat::expect_length(result$rows, 9L)
  testthat::expect_identical(.Random.seed, rng)
  testthat::expect_identical(serialize(bundle, NULL), before)
  testthat::expect_true(all(vapply(result$rows, function(x) x$model_fits_started == 0L, TRUE)))
  bundle$view$synthetic_fixture <- FALSE
  testthat::expect_error(qoi_map_nine(bundle, repo), "accepted-source loader")
  bundle$qualification <- list(physical_release_accepted = TRUE)
  testthat::expect_error(qoi_map_nine(bundle, repo), "revalidate its loader request")
})
testthat::test_that("actual pure state constructors cover all nine without inference", {
  result <- qoi_matrix_checks(qoi_fixture(repo), repo)
  testthat::expect_length(result$rows, 9L)
  testthat::expect_true(all(vapply(result$rows, function(x) x$direct_dim == 2L, TRUE)))
  testthat::expect_false(result$inference_accuracy_assessed)
  testthat::expect_identical(result$model_fits_started, 0L)
})

# These temporary, explicitly fictional decisions test parsing/bindings only.
# They are never written as scientific acceptance evidence in the runtime.
accepted_unit_request <- function() {
  dir <- tempfile("fictional-source-unit-"); dir.create(dir)
  put <- function(name, value) {
    p <- file.path(dir, name); jsonlite::write_json(value, p, auto_unbox = TRUE, pretty = TRUE, digits = 17)
    qoi_identity(p)
  }
  f <- qoi_fixture(repo); assets <- f$fixture_assets; origin <- f$view$origin
  dates <- as.character(seq(as.Date("1993-01-01"), as.Date(origin), by = "day")); n <- length(dates)
  assets$history <- assets$history[rep(seq_len(nrow(assets$history)), length.out = n), ]
  assets$history$date <- dates; rownames(assets$history) <- NULL
  refs <- lapply(names(assets), function(name) {p <- file.path(dir, paste0(name, ".rds")); saveRDS(assets[[name]], p); qoi_identity(p)})
  names(refs) <- names(assets)
  evidence <- put("fictional-evidence.json", list(unit_fixture = TRUE, claim = "No real scientific acceptance"))
  v <- view(); v$profiles$p$publication_status <- "QUALIFIED"; v$profiles$p$accepted_for_model_inputs <- TRUE
  v$accepted_for_model_inputs <- TRUE; v$diagnostic_only <- FALSE
  decision <- put("fictional-decision.json", list(kind = "qualified_source_cohort_decision_v1", schema_version = 1L,
    unit_fixture = TRUE, decision = "ACCEPTED", root_review_approved = TRUE, profile_id = "p",
    provider_dataset_id = v$profiles$p$provider_dataset_id, native_field_id = v$profiles$p$native_field_id,
    eligible_origins = list(origin), evidence_refs = list(evidence), fitting_authorized = FALSE))
  v$accepted_source_decisions <- list(p = decision); source <- put("fictional-source.json", v)
  hash <- function(x) digest::digest(x, algo = "sha256")
  masks <- list(history_precipitation = rep(TRUE, n), history_soil = rep(TRUE, n),
    forecast_precipitation = rep(TRUE, 28L), forecast_soil = rep(TRUE, 28L))
  envelope <- file.path(repo, "config/weather_feature_dependency_envelope_20261209.json")
  profile <- list(profile_id = "existing_weather_feature_preflight_v1",
    envelope = list(path = envelope, sha256 = digest::digest(file = envelope, algo = "sha256")),
    physical_source_identities = list(history_precipitation = refs$history$sha256, history_soil = refs$history$sha256,
      forecast_weather = refs$weather$sha256, response_history = refs$history$sha256),
    origin_information_view = list(origin = origin, information_cutoff_utc = paste0(origin, "T23:59:00Z"),
      identity_sha256 = hash("fictional-information-view")), source_eligibility_masks = masks)
  prep <- list(recipe = "ppt_soil", precip_transform = "identity", scaling = "none", feature_preflight = profile)
  response_masks <- list(gauge = rep(TRUE, n), nwm = rep(TRUE, n), glofas = rep(TRUE, n))
  response_masks$gauge[n] <- FALSE
  manifest <- list(kind = "qualified_origin_information_view_v1", schema_version = 1L, unit_fixture = TRUE,
    root_review_approved = TRUE, origin = origin, study_role = "calibration", source_view = source,
    source_recipe = "base", assets = refs, source_decisions = v$accepted_source_decisions,
    independent_replay_status = "PASS", information_cutoff_utc = paste0(origin, "T23:59:00Z"),
    history_start = "1993-01-01", fitting_authorized = FALSE, preparation = prep,
    history_view = list(start = "1993-01-01", end = origin, response_eligibility_masks = response_masks))
  request <- list(kind = "qualified_origin_input_request_v1", schema_version = 1L, origin = origin,
    study_role = "calibration", source_recipe = "base", source_view = source, assets = refs,
    preparation = prep, direct_settings = f$direct_settings)
  request$origin_manifest <- put("fictional-manifest.json", manifest)
  list(request = qoi_json(put("fictional-request.json", request)), directory = dir)
}
testthat::test_that("accepted-request JSON roundtrip preserves typed masks and named arrays", {
  fixture <- accepted_unit_request(); on.exit(unlink(fixture$directory, recursive = TRUE))
  loaded <- qoi_load_origin(fixture$request, repo)
  testthat::expect_identical(loaded$view$declared_history_start, "1993-01-01")
  testthat::expect_identical(loaded$direct_settings$feature_names, c("PPT", "SOIL"))
  testthat::expect_false(loaded$view$synthetic_fixture)
  testthat::expect_false(loaded$view$fitting_authorized)
  testthat::expect_false(tail(loaded$view$observations$observed[, "gauge"], 1L))
  testthat::expect_true(is.na(tail(loaded$view$observations$raw_cms[, "gauge"], 1L)))
  testthat::expect_length(qoi_map_nine(loaded, repo)$rows, 9L)
  loaded$view$features$X_future[1, 1] <- 999
  testthat::expect_error(qoi_map_nine(loaded, repo), "changed after qualified loading")
})
testthat::test_that("false or nonboolean consumed-weather masks are refused before construction", {
  for (key in c("history_precipitation", "history_soil", "forecast_precipitation", "forecast_soil")) {
    prep <- list(recipe = "ppt_soil", feature_preflight = list(source_eligibility_masks =
      list(history_precipitation = TRUE, history_soil = TRUE, forecast_precipitation = rep(TRUE, 28), forecast_soil = rep(TRUE, 28))))
    prep$feature_preflight$source_eligibility_masks[[key]][1] <- FALSE
    testthat::expect_error(qoi_typed_options(prep, list(feature_names = c("PPT", "SOIL")), "1993-01-01"), "Ineligible")
  }
  prep$feature_preflight$source_eligibility_masks$forecast_soil <- as.list(rep(1, 28))
  testthat::expect_error(qoi_typed_options(prep, list(feature_names = c("PPT", "SOIL")), "1993-01-01"), "boolean")
})
testthat::test_that("one shared history is selected by origin and masked without shifting dates", {
  history <- data.frame(date = c("1993-01-01", "1993-01-02", "1993-01-03"),
    ppt_mm = c(1, 2, 999), soil_m3_m3 = c(.1, .2, .9),
    gauge_cms = c(1, 2, 999), nwm_cms = c(2, 3, 999), glofas_cms = c(3, 4, 999),
    gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  spec <- list(start = "1993-01-01", end = "1993-01-02",
    response_eligibility_masks = list(gauge = c(TRUE, FALSE), nwm = c(TRUE, TRUE), glofas = c(FALSE, TRUE)))
  selected <- qoi_history_view(history, spec, "1993-01-02")
  testthat::expect_identical(selected$date, history$date[1:2])
  testthat::expect_equal(selected$ppt_mm, c(1, 2))
  testthat::expect_true(is.na(selected$gauge_cms[2]))
  testthat::expect_true(is.na(selected$glofas_cms[1]))
  testthat::expect_false(any(selected$nwm_cms == 999))
  testthat::expect_error(qoi_history_view(history[-2, ], spec, "1993-01-02"), "required state date")
  spec$response_eligibility_masks$gauge[2] <- TRUE
  testthat::expect_error(qoi_history_view(history, spec, "1993-01-02"), "closes after")
})
