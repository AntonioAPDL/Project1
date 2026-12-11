repo <- normalizePath(testthat::test_path("..", ".."))
for (file in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R", "shared_model_inputs.R",
  "qualified_origin_inputs.R", "qualified_origin_inputs_v2.R")) source(file.path(repo, "R/calibration", file))
source(file.path(repo, "R/model_audit/shared_consumer_fixture.R"))
source(file.path(repo, "R/model_audit/no_fit_origin_fixture.R"))

# All positive scientific-looking records below are temporary fictional parsing
# fixtures. A sixteen-day 1993 calendar avoids constructing decades of fake data.
v2_unit <- function(origin = "1993-01-16", shared_history = NULL) {
  directory <- tempfile("v2-fictional-only-"); dir.create(directory)
  put <- function(name, value) {
    p <- file.path(directory, name)
    jsonlite::write_json(value, p, auto_unbox = TRUE, pretty = TRUE, digits = 17, null = "null")
    qoi_identity(p)
  }
  canonical <- function(value) jsonlite::fromJSON(jsonlite::toJSON(value,
    auto_unbox = TRUE, digits = 17, null = "null"), simplifyVector = FALSE)
  f <- qoi_fixture(repo); day <- as.Date(origin); n <- as.integer(day - as.Date("1993-01-01")) + 1L
  assets <- f$fixture_assets; assets$history <- assets$history[1:16, ]
  assets$history$date <- as.character(seq(as.Date("1993-01-01"), as.Date("1993-01-16"), by = "day"))
  if (!is.null(shared_history)) assets$history <- readRDS(shared_history$path)
  old_targets <- assets$weather$days$target_date
  assets$weather$days$study_origin <- origin; assets$weather$days$weather_issue_date <- as.character(day - 1)
  assets$weather$days$target_date <- as.character(day + 1:28)
  assets$weather$days$interval_start_utc <- paste0(day + 1:28, "T00:00:00Z")
  assets$weather$days$interval_end_utc <- paste0(day + 2:29, "T00:00:00Z")
  native <- assets$weather$provenance$native_fields
  native$target_date <- as.character(day + match(native$target_date, old_targets))
  assets$weather$provenance$native_fields <- native
  assets$nwm$target_date <- as.character(day + 1:8); assets$glofas$target_date <- as.character(day + 1:28)
  evidence <- put("fictional-evidence.json", list(unit_fixture = TRUE, claim = "No actual scientific acceptance"))
  producer <- file.path(directory, "fictional-producer.txt"); writeLines("fixture producer", producer)
  reader <- file.path(directory, "fictional-reader.txt"); writeLines("separate fixture reader", reader)
  selector <- function(id, role, start, end, asset_role) {
    geo <- put(paste0(id, "-geo.json"), list(kind = "nwm_geographic_scope_decision_v1", unit_fixture = TRUE,
      decision = "ACCEPTED", root_review_approved = TRUE, study_site_id = "11160500",
      native_model_version = "2.0", native_feature_id = 17682474L,
      eligible_origins = as.list(unique(c("1993-01-15", "1993-01-16", origin))), roles = list(role), evidence_refs = list(evidence)))
    native <- put(paste0(id, "-version.json"), list(kind = "nwm_native_version_scope_evidence_v1", unit_fixture = TRUE,
      root_review_approved = TRUE, native_version_qualified = TRUE, native_model_version = "2.0",
      provider_dataset_ids = list(paste0("fictional-", role)), native_field_id = "streamflow",
      component_ids = list(id), roles = list(role), eligible_origins = as.list(unique(c("1993-01-15", "1993-01-16", origin))),
      target_start = start, target_end = end, evidence_refs = list(evidence)))
    list(component_id = id, role = role, native_model_version = "2.0", native_feature_id = 17682474L,
      provider_dataset_id = paste0("fictional-", role), native_field_id = "streamflow", quantity_units = "m3 s-1",
      asset_role = asset_role, target_start = start, target_end = end,
      daily_operator = "arithmetic_native_samples_UTC_day", geographic_scope_decision = geo,
      native_version_scope_evidence = native)
  }
  history <- selector("history", "retrospective", "1993-01-01", "1993-01-16", "history")
  if (!is.null(shared_history)) history <- attr(assets$history, "nwm_selectors_v2")$selectors[[1L]]
  future <- selector("future", "issued_forecast", as.character(day + 1), as.character(day + 8), "nwm")
  future$issue_utc <- paste0(origin, "T12:00:00Z"); future$member_names <- as.list(sprintf("member_%02d", 1:7))
  full_history <- canonical(history); history$target_end <- origin
  metadata <- canonical(list(history_selectors = list(history), forecast_selector = future))
  if (is.null(shared_history)) attr(assets$history, "nwm_selectors_v2") <-
    list(kind = "nwm_shared_history_selector_inventory_v2", selectors = list(full_history))
  attr(assets$nwm, "nwm_selectors_v2") <- metadata$forecast_selector
  refs <- lapply(names(assets), function(name) {
    if (name == "history" && !is.null(shared_history)) return(shared_history)
    path <- file.path(directory, paste0(name, ".rds")); saveRDS(assets[[name]], path); qoi_identity(path)
  }); names(refs) <- names(assets)
  correspondence <- put("fictional-correspondence.json", list(kind = "nwm_history_forecast_correspondence_decision_v1",
    unit_fixture = TRUE, decision = "ACCEPTED", root_review_approved = TRUE, study_site_id = "11160500",
    origin = origin, history_component_ids = list("history"), forecast_component_id = "future", evidence_refs = list(evidence),
    history_asset = refs$history, forecast_asset = refs$nwm, selector_metadata_sha256 = qoi_v2_hash(metadata)))
  binding <- put("fictional-binding.json", c(list(kind = "nwm_origin_source_binding_v2", schema_version = 2L,
    unit_fixture = TRUE, origin = origin, study_site_id = "11160500", history_asset = refs$history,
    forecast_asset = refs$nwm, history_forecast_correspondence_decision = correspondence), metadata))
  observed <- list(history = qoi_v2_hash(list(date = assets$history$date[seq_len(n)], nwm_cms = assets$history$nwm_cms[seq_len(n)],
      nwm_observed = assets$history$nwm_observed[seq_len(n)])),
    forecast = qoi_v2_hash(list(target_date = assets$nwm$target_date,
      members = assets$nwm[, sprintf("member_%02d", 1:7), drop = FALSE])))
  replay <- put("fictional-readback.json", list(kind = "nwm_independent_asset_selector_readback_v2", unit_fixture = TRUE,
    status = "PASS", root_review_approved = TRUE, origin = origin, study_site_id = "11160500",
    binding = binding, history_asset = refs$history, forecast_asset = refs$nwm,
    selector_metadata_sha256 = qoi_v2_hash(metadata), hash_encoding = "R_digest_sha256_serialize_v2",
    physical_array_sha256 = observed, producer_source = qoi_identity(producer), independent_reader_source = qoi_identity(reader),
    native_source_evidence_refs = list(evidence)))
  ids <- c("gauge_utc_history", "nldas_fora_rainf_prefix", "nldas_noah_soil0_10_prefix",
    "gefs_recent_ppt", "gefs_recent_soil", "gefs_future_ppt", "gefs_future_soil",
    "nwm_history", "nwm_future", "glofas_history", "glofas_future")
  profiles <- stats::setNames(lapply(ids, function(id) list(profile_id = id,
    provider_dataset_id = paste0("fictional-", id), native_field_id = if (startsWith(id, "nwm")) "streamflow" else "fictional-field",
    physical_status = "QUALIFIED", attribution_status = "QUALIFIED", numerical_edition_status = "QUALIFIED",
    publication_status = "QUALIFIED", complete_consumed_support = TRUE, accepted_for_model_inputs = TRUE)), ids)
  decisions <- stats::setNames(lapply(ids, function(id) put(paste0(id, "-source.json"),
    list(kind = "qualified_source_cohort_decision_v1", schema_version = 1L, unit_fixture = TRUE,
      decision = "ACCEPTED", root_review_approved = TRUE, profile_id = id,
      provider_dataset_id = profiles[[id]]$provider_dataset_id, native_field_id = profiles[[id]]$native_field_id,
      eligible_origins = list(origin), evidence_refs = list(evidence), nwm_asset_selector_binding = binding,
      fitting_authorized = FALSE))), ids)
  view <- put("fictional-source-view.json", list(kind = "scoped_source_evidence_view_v1", schema_version = 1L,
    unit_fixture = TRUE, profiles = profiles, recipes = list(base = list(required_profile_ids = as.list(ids))),
    origin_roles = stats::setNames(list("calibration"), origin), accepted_source_decisions = decisions,
    accepted_for_model_inputs = TRUE, diagnostic_only = FALSE))
  envelope <- file.path(repo, "config/weather_feature_dependency_envelope_20261209.json")
  feature <- list(profile_id = "existing_weather_feature_preflight_v1",
    envelope = list(path = envelope, sha256 = digest::digest(file = envelope, algo = "sha256")),
    physical_source_identities = list(history_precipitation = refs$history$sha256,
      history_soil = refs$history$sha256, forecast_weather = refs$weather$sha256, response_history = refs$history$sha256),
    origin_information_view = list(origin = origin, information_cutoff_utc = paste0(origin, "T23:59:00Z"),
      identity_sha256 = qoi_v2_hash("fictional-information-view")),
    source_eligibility_masks = list(history_precipitation = rep(TRUE, n), history_soil = rep(TRUE, n),
      forecast_precipitation = rep(TRUE, 28), forecast_soil = rep(TRUE, 28)))
  prep <- list(recipe = "ppt_soil", precip_transform = "identity", scaling = "none", feature_preflight = feature)
  masks <- list(gauge = c(rep(TRUE, n - 1L), FALSE), nwm = rep(TRUE, n), glofas = rep(TRUE, n))
  request <- list(kind = "qualified_origin_input_request_v2", schema_version = 2L, origin = origin,
    study_role = "calibration", source_recipe = "base", source_view = view, assets = refs,
    preparation = prep, direct_settings = f$direct_settings, nwm_binding = binding, nwm_independent_readback = replay)
  manifest <- c(list(kind = "qualified_origin_information_view_v2", schema_version = 2L, unit_fixture = TRUE,
    root_review_approved = TRUE, source_decisions = decisions, independent_replay_status = "PASS",
    information_cutoff_utc = paste0(origin, "T23:59:00Z"), history_start = "1993-01-01", fitting_authorized = FALSE,
    history_view = list(start = "1993-01-01", end = origin, response_eligibility_masks = masks)),
    request[setdiff(names(request), c("kind", "schema_version"))])
  request$origin_manifest <- put("fictional-manifest.json", manifest)
  request <- canonical(request)
  list(request = request, directory = directory, put = put, canonical = canonical, metadata = metadata)
}

v2_rebind <- function(f, request, binding) {
  correspondence <- qoi_json(binding$history_forecast_correspondence_decision)
  correspondence$selector_metadata_sha256 <- qoi_v2_hash(f$canonical(binding[c("history_selectors", "forecast_selector")]))
  binding$history_forecast_correspondence_decision <- f$put("changed-correspondence.json", correspondence)
  request$nwm_binding <- f$put("changed-binding.json", binding)
  replay <- qoi_json(request$nwm_independent_readback)
  replay$binding <- request$nwm_binding
  replay$selector_metadata_sha256 <- qoi_v2_hash(f$canonical(binding[c("history_selectors", "forecast_selector")]))
  request$nwm_independent_readback <- f$put("changed-independent.json", replay)
  manifest <- qoi_json(request$origin_manifest); decisions <- manifest$source_decisions
  for (id in c("nwm_history", "nwm_future")) {
    value <- qoi_json(decisions[[id]]); value$nwm_asset_selector_binding <- request$nwm_binding
    decisions[[id]] <- f$put(paste0("changed-", id, ".json"), value)
  }
  list(request = f$canonical(request), decisions = f$canonical(decisions))
}


testthat::test_that("V2 positive sixteen-day fictional load and all nine mappings revalidate without fitting", {
  f <- v2_unit(); on.exit(unlink(f$directory, recursive = TRUE))
  set.seed(419); seed <- .Random.seed
  bundle <- qoi_v2_load_origin(f$request, repo)
  testthat::expect_equal(nrow(bundle$view$features$X_history), 16L)
  testthat::expect_true(all(apply(bundle$view$features$X_history, 2, stats::sd) > 0))
  mapped <- qoi_v2_map_nine(bundle, repo)
  testthat::expect_length(mapped$rows, 9L)
  testthat::expect_identical(mapped$model_fits_started, 0L)
  testthat::expect_false(mapped$fitting_authorized)
  testthat::expect_identical(.Random.seed, seed)
  bundle$view$features$X_future[1, 1] <- 99
  testthat::expect_error(qoi_v2_map_nine(bundle, repo), "changed after qualified loading")
  testthat::expect_error(qoi_map_nine(qoi_v2_load_origin(f$request, repo), repo), "Versioned origin input request")
})

testthat::test_that("source hold precedes both native metadata and physical canaries at every actual origin", {
  path <- "/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json"
  testthat::skip_if_not(file.exists(path))
  ref <- qoi_identity(path); view <- qoi_json(ref)
  for (origin in names(view$origin_roles)) {
    request <- list(kind = "qualified_origin_input_request_v2", schema_version = 2L, source_view = ref,
      source_recipe = "nldas_prefix_gefs_recent", origin = origin,
      nwm_binding = list(path = "/native-canary-must-not-open", bytes = 0, sha256 = "invalid"),
      assets = list(history = list(path = "/physical-canary-must-not-open", bytes = 0, sha256 = "invalid")))
    testthat::expect_error(qoi_v2_load_origin(request, repo), "HOLD_SOURCE_QUALIFICATION")
  }
})

testthat::test_that("typed identifiers, duplicates and reference identities cannot masquerade as V2 metadata", {
  testthat::expect_error(qoi_v2_strings(list(role = "issued_forecast"), "Roles"), "named-object")
  testthat::expect_error(qoi_v2_strings(list(TRUE), "Roles"), "non-string")
  testthat::expect_error(qoi_v2_tree(structure(list(1, 2), names = c("x", "x"))), "Duplicate")
  testthat::expect_error(qoi_v2_tree(list(x = Inf)), "Nonfinite")
  for (x in list(TRUE, "2", list(2), c(2, 2), NA_real_)) {
    testthat::expect_error(qoi_v2_load_origin(list(kind = "qualified_origin_input_request_v2", schema_version = x), repo), "version-2|Nonfinite")
  }
  p <- tempfile(); writeLines('{"x":1,"x":2}', p)
  testthat::expect_error(qoi_v2_ref(qoi_identity(p), qoi_v2_cache()), "Duplicate")
  unlink(p)
})

testthat::test_that("native version, feature, gauge, role and evidence scope changes are refused", {
  for (change in c("version", "feature", "gauge", "role", "origin", "no_native_evidence", "source_decision", "reader")) {
    f <- v2_unit()
    request <- f$request; manifest <- qoi_json(request$origin_manifest)
    binding <- qoi_json(request$nwm_binding); s <- binding$forecast_selector
    if (change == "version") s$native_model_version <- "2.1"
    if (change == "feature") s$native_feature_id <- 17684066L
    if (change == "role") s$role <- "retrospective"
    if (change %in% c("gauge", "origin")) {
      geo <- qoi_json(s$geographic_scope_decision)
      if (change == "gauge") geo$study_site_id <- "11161000"
      if (change == "origin") geo$eligible_origins <- list("1993-01-17")
      s$geographic_scope_decision <- f$put("changed-geo.json", geo)
    }
    if (change == "no_native_evidence") s$native_version_scope_evidence <- NULL
    binding$forecast_selector <- s; rebound <- v2_rebind(f, request, binding)
    request <- rebound$request; decisions <- rebound$decisions
    if (change == "source_decision") {
      decision <- qoi_json(decisions$nwm_future)
      decision$nwm_asset_selector_binding <- NULL
      decisions$nwm_future <- f$put("changed-source.json", decision)
    }
    if (change == "reader") {
      readback <- qoi_json(request$nwm_independent_readback); readback$independent_reader_source <- readback$producer_source
      request$nwm_independent_readback <- f$put("changed-replay.json", readback)
    }
    testthat::expect_error(qoi_v2_validate_nwm_binding(request, manifest, decisions), "V2:", info = change)
    unlink(f$directory, recursive = TRUE)
  }
})


testthat::test_that("all accepted source decisions remain in the final metadata recheck closure", {
  f <- v2_unit(); on.exit(unlink(f$directory, recursive = TRUE))
  cache <- qoi_v2_cache(); view <- qoi_v2_ref(f$request$source_view, cache)
  decisions <- qoi_v2_accepted_decisions(view, f$request$source_recipe, f$request$origin, cache)
  testthat::expect_true(all(vapply(decisions, function(ref) ref$path %in% names(cache$refs), TRUE)))
  writeLines('{}', decisions$glofas_history$path)
  testthat::expect_error(qoi_v2_recheck(cache), "identity changed")
})

testthat::test_that("the current V2 bundle cannot omit a required source via a smaller registered recipe", {
  f <- v2_unit(); on.exit(unlink(f$directory, recursive = TRUE))
  request <- f$request; view <- qoi_json(request$source_view)
  view$recipes$base$required_profile_ids <- setdiff(unlist(view$recipes$base$required_profile_ids), "nldas_noah_soil0_10_prefix")
  request$source_view <- f$put("incomplete-view.json", view)
  request$origin_manifest <- list(path = "/unsupported-recipe-manifest-canary", bytes = 0, sha256 = "invalid")
  testthat::expect_error(qoi_v2_load_origin(request, repo), "eleven-profile recipe only")
})

testthat::test_that("correspondence decisions bind exact selected metadata and physical asset references", {
  for (change in c("metadata_hash", "history_asset", "forecast_asset", "component_ids")) {
    f <- v2_unit(); request <- f$request; manifest <- qoi_json(request$origin_manifest)
    binding <- qoi_json(request$nwm_binding); correspondence <- qoi_json(binding$history_forecast_correspondence_decision)
    if (change == "metadata_hash") correspondence$selector_metadata_sha256 <- paste(rep("0", 64), collapse = "")
    if (change == "history_asset") correspondence$history_asset <- request$assets$weather
    if (change == "forecast_asset") correspondence$forecast_asset <- request$assets$glofas
    if (change == "component_ids") correspondence$history_component_ids <- list("unrelated")
    binding$history_forecast_correspondence_decision <- f$put("wrong-correspondence.json", correspondence)
    request$nwm_binding <- f$put("wrong-correspondence-binding.json", binding)
    testthat::expect_error(qoi_v2_validate_nwm_binding(request, manifest, manifest$source_decisions),
      "Historical/forecast correspondence", info = change)
    unlink(f$directory, recursive = TRUE)
  }
})

testthat::test_that("shared history inventory supports two origins without duplicating the physical table", {
  late <- v2_unit(); on.exit(unlink(late$directory, recursive = TRUE), add = TRUE)
  early <- v2_unit("1993-01-15", late$request$assets$history)
  on.exit(unlink(early$directory, recursive = TRUE), add = TRUE)
  testthat::expect_identical(early$request$assets$history, late$request$assets$history)
  a <- qoi_v2_load_origin(early$request, repo); b <- qoi_v2_load_origin(late$request, repo)
  testthat::expect_equal(nrow(a$view$features$X_history), 15L)
  testthat::expect_equal(nrow(b$view$features$X_history), 16L)
  testthat::expect_equal(a$view$physical$history$date, b$view$physical$history$date[1:15])
  testthat::expect_length(qoi_v2_map_nine(a, repo)$rows, 9L)
  testthat::expect_length(qoi_v2_map_nine(b, repo)$rows, 9L)
  manifest <- qoi_json(early$request$origin_manifest)
  validation <- qoi_v2_validate_nwm_binding(early$request, manifest, manifest$source_decisions)
  full <- readRDS(early$request$assets$history$path); forecast <- readRDS(early$request$assets$nwm$path)
  full$nwm_cms[16] <- 999 # outside this origin's consumed prefix, never a new accepted file
  testthat::expect_silent(qoi_v2_physical_nwm(full, forecast, validation))
  full$nwm_cms[15] <- 999
  testthat::expect_error(qoi_v2_physical_nwm(full, forecast, validation), "Physical NWM arrays")
})

v2_gap <- function(f) {
  binding <- qoi_json(f$request$nwm_binding)
  history <- binding$history_selectors[[1L]]; history$target_end <- "1993-01-15"
  gap <- binding$history_selectors[[1L]]; gap$component_id <- "gap"; gap$role <- "forecast_gapfill"
  gap$target_start <- gap$target_end <- "1993-01-16"
  gap$issue_utc <- "1993-01-15T00:00:00Z"; gap$valid_utc <- "1993-01-17T00:00:00Z"; gap$lead_hours <- 48L
  gap$exception_label <- "Fictional labelled earlier-issued sample"
  gap$native_support_operator <- "UTC_day_samples_with_closing_midnight"
  geo <- qoi_json(gap$geographic_scope_decision); geo$roles <- list("forecast_gapfill")
  gap$geographic_scope_decision <- f$put("gap-geo.json", geo)
  native <- qoi_json(gap$native_version_scope_evidence); native$component_ids <- list("gap")
  native$roles <- list("forecast_gapfill")
  gap$native_version_scope_evidence <- f$put("gap-native.json", native)
  binding$history_selectors <- list(history, gap)
  correspondence <- qoi_json(binding$history_forecast_correspondence_decision)
  correspondence$history_component_ids <- list("history", "gap")
  binding$history_forecast_correspondence_decision <- f$put("gap-correspondence.json", correspondence)
  binding
}

testthat::test_that("labelled native gapfill UTC support and leads are checked without rejecting closing midnight", {
  for (change in c("closing_valid", "ordinary_valid", "naive", "nonUTC", "future_issue", "lead", "bool_lead",
    "later_next_day", "missing_label", "closing_without_operator", "overlap", "duplicate_id")) {
    f <- v2_unit(); binding <- v2_gap(f); gap <- binding$history_selectors[[2L]]
    if (change == "ordinary_valid") {gap$valid_utc <- "1993-01-16T12:00:00Z"; gap$lead_hours <- 36L; gap$native_support_operator <- "UTC_day_instantaneous_samples"}
    if (change == "naive") gap$issue_utc <- "1993-01-15T00:00:00"
    if (change == "nonUTC") gap$issue_utc <- "1993-01-15T00:00:00-08:00"
    if (change == "future_issue") {gap$issue_utc <- "1993-01-17T00:00:00Z"; gap$lead_hours <- 0L}
    if (change == "lead") gap$lead_hours <- 47L
    if (change == "bool_lead") gap$lead_hours <- TRUE
    if (change == "later_next_day") {gap$valid_utc <- "1993-01-17T01:00:00Z"; gap$lead_hours <- 49L}
    if (change == "missing_label") gap$exception_label <- NULL
    if (change == "closing_without_operator") gap$native_support_operator <- "UTC_day_instantaneous_samples"
    if (change == "overlap") binding$history_selectors[[1L]]$target_end <- "1993-01-16"
    if (change == "duplicate_id") {
      binding$history_selectors <- rep(binding$history_selectors[1L], 2L)
    } else binding$history_selectors[[2L]] <- gap
    rebound <- v2_rebind(f, f$request, binding)
    action <- function() qoi_v2_validate_nwm_binding(rebound$request,
      qoi_json(f$request$origin_manifest), rebound$decisions)
    if (change %in% c("closing_valid", "ordinary_valid")) testthat::expect_type(action(), "list")
    else testthat::expect_error(action(), "V2:", info = change)
    unlink(f$directory, recursive = TRUE)
  }
})

testthat::test_that("physical selector metadata and observed arrays require independent agreement", {
  f <- v2_unit(); on.exit(unlink(f$directory, recursive = TRUE))
  manifest <- qoi_json(f$request$origin_manifest)
  validation <- qoi_v2_validate_nwm_binding(f$request, manifest, manifest$source_decisions)
  history <- readRDS(f$request$assets$history$path); forecast <- readRDS(f$request$assets$nwm$path)
  testthat::expect_silent(qoi_v2_physical_nwm(history, forecast, validation))
  bad <- history; attr(bad, "nwm_selectors_v2") <- NULL
  testthat::expect_error(qoi_v2_physical_nwm(bad, forecast, validation), "selector metadata")
  bad <- forecast; bad$member_01[1] <- bad$member_01[1] + 1
  testthat::expect_error(qoi_v2_physical_nwm(history, bad, validation), "Physical NWM arrays")
  ref <- validation$metadata$forecast_selector$native_version_scope_evidence
  writeLines('{}', ref$path)
  testthat::expect_error(qoi_v2_recheck(validation$cache), "identity changed")
})

testthat::test_that("V2 synthetic mapping uses nonconstant inputs and preserves direct effects and product identities", {
  bundle <- qoi_fixture(repo); before <- serialize(bundle, NULL)
  mapped <- qoi_v2_map_nine(bundle, repo)
  testthat::expect_length(mapped$rows, 9L)
  testthat::expect_identical(mapped$real_origin_mappings_run, 0L)
  testthat::expect_identical(serialize(bundle, NULL), before)
  testthat::expect_length(unique(vapply(mapped$rows, function(x) x$binding$feature_identity_sha256, "")), 1L)
  testthat::expect_length(unique(vapply(mapped$rows, function(x) x$binding$product_identity_sha256, "")), 1L)
  bundle$view$synthetic_fixture <- FALSE
  testthat::expect_error(qoi_v2_map_nine(bundle, repo), "V2 loader")
})

testthat::test_that("V2 command exercises the nonconstant fixture and all actual held canaries", {
  view <- "/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json"
  testthat::skip_if_not(file.exists(view))
  output <- tempfile(fileext = ".json"); on.exit(unlink(output))
  command <- file.path(R.home("bin"), "Rscript")
  result <- system2(command, c("--vanilla", shQuote(file.path(repo, "scripts/check_qualified_origin_inputs_v2.R")),
    "fixture", shQuote(repo), shQuote(output), shQuote(view)), stdout = TRUE, stderr = TRUE)
  testthat::expect_null(attr(result, "status"), info = paste(result, collapse = "\n"))
  report <- jsonlite::fromJSON(output, simplifyVector = FALSE)
  testthat::expect_equal(report$historical_fixture_states, 48L)
  testthat::expect_equal(report$real_origins_source_inspected, 51L)
  testthat::expect_equal(report$real_origin_mappings_run, 0L)
  testthat::expect_true(report$rng_unchanged)
  testthat::expect_true(report$nonconstant_weather_fixture)
})
