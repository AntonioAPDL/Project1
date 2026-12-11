# Additive, source-aware NWM binding enforcement. Sourcing performs no I/O.
# Source shared_inputs_v2.R, shared_product_forecasts_v2.R,
# shared_model_inputs.R and qualified_origin_inputs.R first.
qoi_v2_scalar <- function(x, type = "character") {
  length(x) == 1L && !is.na(x) && switch(type,
    character = is.character(x) && nzchar(x), logical = is.logical(x),
    integer = is.numeric(x) && is.finite(x) && x == floor(x), FALSE)
}
qoi_v2_need <- function(ok, message) qoi_require(ok, paste0("V2: ", message))
qoi_v2_strings <- function(x, label) {
  qoi_v2_need(is.list(x) || is.character(x), paste(label, "requires explicit strings"))
  if (is.list(x)) qoi_v2_need(is.null(names(x)) && all(vapply(x, qoi_v2_scalar, TRUE)),
    paste(label, "has named-object or non-string values"))
  x <- unlist(x, use.names = FALSE)
  qoi_v2_need(is.character(x) && length(x) > 0L && !anyNA(x) && all(nzchar(x)) && !anyDuplicated(x),
    paste(label, "requires distinct strings")); x
}
qoi_v2_day <- function(x, label) {
  qoi_v2_need(qoi_v2_scalar(x) && grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", x), paste(label, "requires ISO day"))
  d <- tryCatch(as.Date(x), error = function(e) as.Date(NA_character_))
  qoi_v2_need(!is.na(d) && identical(as.character(d), x), paste(label, "is not a valid ISO day")); d
}
qoi_v2_utc <- function(x, label) {
  qoi_v2_need(qoi_v2_scalar(x) && grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|\\+00:00)$", x),
    paste(label, "requires explicit UTC seconds"))
  normalized <- sub("\\+00:00$", "Z", x)
  value <- as.POSIXct(strptime(normalized, "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"))
  qoi_v2_need(!is.na(value) && identical(format(value, "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"), normalized),
    paste(label, "is invalid UTC")); value
}
qoi_v2_hash <- function(value) digest::digest(value, algo = "sha256", serializeVersion = 2L)
qoi_v2_tree <- function(x) {
  qoi_names(x)
  if (is.numeric(x)) qoi_v2_need(all(is.finite(x)), "Nonfinite metadata number")
  if (is.list(x)) invisible(lapply(x, qoi_v2_tree))
  invisible(x)
}
qoi_v2_cache <- function() {
  e <- new.env(parent = emptyenv()); e$documents <- list(); e$refs <- list(); e$bytes <- 0; e
}
qoi_v2_ref <- function(ref, cache, parse = TRUE) {
  qoi_v2_need(is.list(ref) && setequal(names(ref), c("path", "bytes", "sha256")) &&
    !anyDuplicated(names(ref)) && qoi_v2_scalar(ref$path) &&
    qoi_v2_scalar(ref$bytes, "integer") && ref$bytes >= 0 &&
    qoi_v2_scalar(ref$sha256) && grepl("^[0-9a-f]{64}$", ref$sha256), "Exact typed evidence identity required")
  key <- ref$path
  if (key %in% names(cache$refs)) {
    qoi_v2_need(identical(cache$refs[[key]], ref), "Conflicting identities for one evidence path")
  } else {
    qoi_v2_need(length(cache$refs) < 4096L && cache$bytes + ref$bytes <= 32 * 1024^2,
      "Finite metadata closure exceeded")
    qoi_checked(ref, 2 * 1024^2)
    cache$refs[[key]] <- ref; cache$bytes <- cache$bytes + ref$bytes
  }
  if (!parse) return(invisible(ref))
  if (!key %in% names(cache$documents)) {
    value <- jsonlite::fromJSON(key, simplifyVector = FALSE); qoi_v2_tree(value)
    qoi_v2_need(is.list(value) && !is.null(names(value)), "Named metadata document required")
    cache$documents[[key]] <- value
  }
  cache$documents[[key]]
}
qoi_v2_evidence <- function(refs, cache, label) {
  qoi_v2_need(is.list(refs) && length(refs) > 0L && length(refs) <= 4096L,
    paste(label, "needs independent evidence references"))
  invisible(lapply(refs, qoi_v2_ref, cache = cache, parse = FALSE))
}
qoi_v2_recheck <- function(cache) invisible(lapply(cache$refs, qoi_checked, maximum = 2 * 1024^2))
qoi_v2_accepted_decisions <- function(view, recipe, origin, cache) {
  decisions <- qoi_validate_decisions(view, recipe, origin)
  for (ref in decisions) {
    decision <- qoi_v2_ref(ref, cache)
    qoi_v2_evidence(decision$evidence_refs, cache, "Accepted source decision")
  }
  decisions
}

qoi_v2_validate_nwm_binding <- function(request, manifest, decisions, cache = qoi_v2_cache()) {
  binding <- qoi_v2_ref(request$nwm_binding, cache)
  replay <- qoi_v2_ref(request$nwm_independent_readback, cache)
  origin <- qoi_v2_day(request$origin, "Origin"); site <- "11160500"
  qoi_v2_need(identical(binding$kind, "nwm_origin_source_binding_v2") &&
    qoi_v2_scalar(binding$schema_version, "integer") && binding$schema_version == 2 &&
    identical(binding$origin, request$origin) && identical(binding$study_site_id, site) &&
    identical(binding$history_asset, request$assets$history) && identical(binding$forecast_asset, request$assets$nwm),
    "NWM binding does not select the exact physical assets")
  history <- binding$history_selectors; future <- binding$forecast_selector
  qoi_v2_need(is.list(history) && length(history) > 0L && length(history) <= 4096L &&
    is.list(future), "Historical and future selectors required")
  selectors <- c(history, list(future)); ids <- character(); starts <- ends <- as.Date(character())
  for (i in seq_along(selectors)) {
    s <- selectors[[i]]; forecast <- i == length(selectors)
    qoi_v2_need(is.list(s) && qoi_v2_scalar(s$component_id) &&
      qoi_v2_scalar(s$native_model_version) && grepl("^[0-9]+\\.[0-9]+(\\.[0-9]+)?$", s$native_model_version) &&
      qoi_v2_scalar(s$native_feature_id, "integer") && s$native_feature_id > 0 &&
      qoi_v2_scalar(s$provider_dataset_id) && identical(s$native_field_id, "streamflow") &&
      identical(s$quantity_units, "m3 s-1") && identical(s$asset_role, if (forecast) "nwm" else "history"),
      "Native selector type, field, quantity or asset role differs")
    qoi_v2_need(if (forecast) identical(s$role, "issued_forecast") else
      qoi_v2_scalar(s$role) && s$role %in% c("retrospective", "forecast_gapfill"), "Native selector role differs")
    ids <- c(ids, s$component_id)
    first <- qoi_v2_day(s$target_start, "Selector start"); last <- qoi_v2_day(s$target_end, "Selector end")
    qoi_v2_need(first <= last, "Reversed selector targets")
    qoi_v2_need(identical(s$daily_operator, "arithmetic_native_samples_UTC_day"), "Explicit UTC daily operator required")
    if (forecast) {
      qoi_v2_need(first == origin + 1L && last == origin + 8L, "NWM forecast must cover T+1 through T+8")
      issue <- qoi_v2_utc(s$issue_utc, "Forecast issue")
      qoi_v2_need(issue <= qoi_v2_utc(paste0(request$origin, "T23:59:00Z"), "Information deadline"),
        "Forecast issued after information deadline")
      qoi_v2_need(identical(qoi_v2_strings(s$member_names, "Forecast members"), sprintf("member_%02d", 1:7)),
        "Exact seven NWM members required")
    } else {
      qoi_v2_need(first >= as.Date("1993-01-01") && last <= origin, "Historical selector outside state calendar")
      starts <- c(starts, first); ends <- c(ends, last)
    }
    if (identical(s$role, "forecast_gapfill")) {
      qoi_v2_need(first == last && qoi_v2_scalar(s$exception_label), "Gapfill needs one labelled target day")
      issue <- qoi_v2_utc(s$issue_utc, "Gapfill issue"); valid <- qoi_v2_utc(s$valid_utc, "Gapfill validity")
      deadline <- qoi_v2_utc(paste0(request$origin, "T23:59:00Z"), "Information deadline")
      qoi_v2_need(issue <= valid && issue <= deadline && qoi_v2_scalar(s$lead_hours, "integer") &&
        s$lead_hours >= 0 && as.numeric(difftime(valid, issue, units = "hours")) == s$lead_hours,
        "Gapfill issue, validity, native lead or information deadline differs")
      start <- qoi_v2_utc(paste0(s$target_start, "T00:00:00Z"), "Gapfill start")
      closing <- start + 86400
      qoi_v2_need(qoi_v2_scalar(s$native_support_operator) &&
        s$native_support_operator %in% c("UTC_day_instantaneous_samples", "UTC_day_samples_with_closing_midnight") &&
        valid >= start && if (identical(s$native_support_operator, "UTC_day_samples_with_closing_midnight"))
          valid <= closing else valid < closing, "Gapfill valid time outside explicit native support")
    }
    geographic <- qoi_v2_ref(s$geographic_scope_decision, cache)
    qoi_v2_need(identical(geographic$kind, "nwm_geographic_scope_decision_v1") &&
      identical(geographic$decision, "ACCEPTED") && identical(geographic$root_review_approved, TRUE) &&
      identical(geographic$study_site_id, site) && identical(geographic$native_model_version, s$native_model_version) &&
      identical(geographic$native_feature_id, s$native_feature_id) &&
      request$origin %in% qoi_v2_strings(geographic$eligible_origins, "Geographic origins") &&
      s$role %in% qoi_v2_strings(geographic$roles, "Geographic roles"),
      "Geographic decision does not cover gauge, native version, feature, role and origin")
    qoi_v2_evidence(geographic$evidence_refs, cache, "Geographic decision")
    native <- qoi_v2_ref(s$native_version_scope_evidence, cache)
    qoi_v2_need(identical(native$kind, "nwm_native_version_scope_evidence_v1") &&
      identical(native$root_review_approved, TRUE) && identical(native$native_version_qualified, TRUE) &&
      identical(native$native_model_version, s$native_model_version) &&
      s$provider_dataset_id %in% qoi_v2_strings(native$provider_dataset_ids, "Native provider datasets") &&
      identical(native$native_field_id, s$native_field_id) &&
      s$component_id %in% qoi_v2_strings(native$component_ids, "Native component IDs") &&
      s$role %in% qoi_v2_strings(native$roles, "Native roles") &&
      request$origin %in% qoi_v2_strings(native$eligible_origins, "Native origins") &&
      first >= qoi_v2_day(native$target_start, "Native evidence start") &&
      last <= qoi_v2_day(native$target_end, "Native evidence end"),
      "Native version evidence does not cover the component scope")
    qoi_v2_evidence(native$evidence_refs, cache, "Native version decision")
  }
  qoi_v2_need(!anyDuplicated(ids), "Duplicate NWM component IDs")
  order <- order(starts); qoi_v2_need(starts[order][1L] == as.Date("1993-01-01") &&
    tail(ends[order], 1L) == origin &&
    (length(starts) == 1L || all(starts[order][-1L] == head(ends[order], -1L) + 1L)),
    "Historical selectors have a gap, overlap or incomplete end")
  metadata <- list(history_selectors = history, forecast_selector = future)
  correspondence <- qoi_v2_ref(binding$history_forecast_correspondence_decision, cache)
  qoi_v2_need(identical(correspondence$kind, "nwm_history_forecast_correspondence_decision_v1") &&
    identical(correspondence$decision, "ACCEPTED") && identical(correspondence$root_review_approved, TRUE) &&
    identical(correspondence$study_site_id, site) && identical(correspondence$origin, request$origin) &&
    identical(correspondence$history_asset, request$assets$history) &&
    identical(correspondence$forecast_asset, request$assets$nwm) &&
    identical(correspondence$selector_metadata_sha256, qoi_v2_hash(metadata)) &&
    setequal(qoi_v2_strings(correspondence$history_component_ids, "Correspondence history"), head(ids, -1L)) &&
    identical(correspondence$forecast_component_id, future$component_id),
    "Historical/forecast correspondence does not bind every component")
  qoi_v2_evidence(correspondence$evidence_refs, cache, "Historical/forecast correspondence")
  for (id in c("nwm_history", "nwm_future")) {
    qoi_v2_need(id %in% names(decisions), "Separate accepted NWM history/future decisions required")
    decision <- qoi_v2_ref(decisions[[id]], cache)
    qoi_v2_need(identical(decision$nwm_asset_selector_binding, request$nwm_binding),
      "NWM accepted source decision does not bind these geographic selectors")
  }
  qoi_v2_need(identical(replay$kind, "nwm_independent_asset_selector_readback_v2") &&
    identical(replay$status, "PASS") && identical(replay$root_review_approved, TRUE) &&
    identical(replay$origin, request$origin) && identical(replay$study_site_id, site) &&
    identical(replay$binding, request$nwm_binding) && identical(replay$history_asset, request$assets$history) &&
    identical(replay$forecast_asset, request$assets$nwm) &&
    identical(replay$selector_metadata_sha256, qoi_v2_hash(metadata)) &&
    identical(replay$hash_encoding, "R_digest_sha256_serialize_v2"), "Independent NWM readback scope differs")
  qoi_v2_ref(replay$producer_source, cache, FALSE); qoi_v2_ref(replay$independent_reader_source, cache, FALSE)
  qoi_v2_need(!identical(replay$producer_source$sha256, replay$independent_reader_source$sha256),
    "Independent readback must identify a separate reader")
  qoi_v2_evidence(replay$native_source_evidence_refs, cache, "Independent native/daily replay")
  qoi_v2_need(is.list(replay$physical_array_sha256) &&
    setequal(names(replay$physical_array_sha256), c("history", "forecast")) &&
    all(vapply(replay$physical_array_sha256, function(x) qoi_v2_scalar(x) && grepl("^[0-9a-f]{64}$", x), TRUE)),
    "Independent observed physical-array hashes required")
  list(metadata = metadata, replay = replay, cache = cache,
    binding_ref = request$nwm_binding, readback_ref = request$nwm_independent_readback)
}

qoi_v2_physical_nwm <- function(history, forecast, validation) {
  inventory <- attr(history, "nwm_selectors_v2", exact = TRUE)
  if (is.list(inventory) && identical(inventory$kind, "nwm_shared_history_selector_inventory_v2")) {
    qoi_v2_tree(inventory)
    qoi_v2_need(is.list(inventory$selectors) && length(inventory$selectors) > 0L &&
      length(inventory$selectors) <= 4096L, "Explicit shared history selector inventory required")
    ids <- vapply(inventory$selectors, function(x) {
      qoi_v2_need(is.list(x) && qoi_v2_scalar(x$component_id), "Shared selector component ID missing"); x$component_id
    }, "")
    qoi_v2_need(!anyDuplicated(ids), "Duplicate shared history component IDs")
    for (selected in validation$metadata$history_selectors) {
      qoi_v2_need(selected$component_id %in% ids, "Selected component is absent from shared history inventory")
      actual <- inventory$selectors[[match(selected$component_id, ids)]]
      fields <- setdiff(names(selected), c("target_start", "target_end"))
      qoi_v2_need(setequal(names(selected), names(actual)) && identical(selected[fields], actual[fields]) &&
        qoi_v2_day(selected$target_start, "Selected start") >= qoi_v2_day(actual$target_start, "Shared start") &&
        qoi_v2_day(selected$target_end, "Selected end") <= qoi_v2_day(actual$target_end, "Shared end"),
        "Shared physical selector metadata differs beyond temporal subsetting")
    }
  } else qoi_v2_need(identical(inventory, validation$metadata$history_selectors),
    "Physical asset selector metadata differs from qualified NWM binding")
  qoi_v2_need(identical(attr(forecast, "nwm_selectors_v2", exact = TRUE), validation$metadata$forecast_selector),
    "Physical forecast selector metadata differs from qualified NWM binding")
  qoi_v2_need(is.data.frame(history) && all(c("date", "nwm_cms", "nwm_observed") %in% names(history)) &&
    is.data.frame(forecast) && "target_date" %in% names(forecast), "NWM physical columns are missing")
  dates <- shared_inputs_v2_dates(history$date, "Shared NWM history")
  qoi_v2_need(!anyDuplicated(dates) && !is.unsorted(dates), "Shared NWM dates must be ordered and unique")
  wanted <- as.character(seq(as.Date("1993-01-01"), as.Date(validation$replay$origin), by = "day"))
  picked <- match(wanted, history$date)
  qoi_v2_need(!anyNA(picked), "Shared NWM history lacks consumed dates")
  consumed <- history[picked, , drop = FALSE]
  observed <- list(history = qoi_v2_hash(list(date = consumed$date, nwm_cms = consumed$nwm_cms,
      nwm_observed = consumed$nwm_observed)),
    forecast = qoi_v2_hash(list(target_date = forecast$target_date,
      members = forecast[, sprintf("member_%02d", 1:7), drop = FALSE])))
  qoi_v2_need(identical(observed, validation$replay$physical_array_sha256),
    "Physical NWM arrays differ from independent native/daily readback")
  invisible(observed)
}

qoi_v2_load_origin <- function(request, repo_root = getwd()) {
  qoi_v2_tree(request)
  qoi_v2_need(identical(request$kind, "qualified_origin_input_request_v2") &&
    qoi_v2_scalar(request$schema_version, "integer") && request$schema_version == 2,
    "Explicit version-2 request required")
  cache <- qoi_v2_cache(); view <- qoi_v2_ref(request$source_view, cache)
  status <- qoi_source_disposition(view, request$source_recipe, request$origin)
  qoi_require(isTRUE(status$scientific_flags_ready), "HOLD_SOURCE_QUALIFICATION: V2 NWM metadata and physical assets were not opened")
  required <- c("gauge_utc_history", "nldas_fora_rainf_prefix", "nldas_noah_soil0_10_prefix",
    "gefs_recent_ppt", "gefs_recent_soil", "gefs_future_ppt", "gefs_future_soil",
    "nwm_history", "nwm_future", "glofas_history", "glofas_future")
  qoi_v2_need(all(required %in% unlist(view$recipes[[request$source_recipe]]$required_profile_ids, use.names = FALSE)),
    "V2 supports the complete NLDAS-prefix/GEFS eleven-profile recipe only")
  qoi_v2_need(identical(request$study_role, view$origin_roles[[request$origin]]), "Registered study role differs")
  decisions <- qoi_v2_accepted_decisions(view, request$source_recipe, request$origin, cache)
  manifest <- qoi_v2_ref(request$origin_manifest, cache)
  qoi_v2_need(identical(manifest$kind, "qualified_origin_information_view_v2") &&
    qoi_v2_scalar(manifest$schema_version, "integer") && manifest$schema_version == 2 &&
    identical(manifest$root_review_approved, TRUE) && identical(manifest$origin, request$origin) &&
    identical(manifest$study_role, request$study_role) && identical(manifest$source_view, request$source_view) &&
    identical(manifest$source_recipe, request$source_recipe) && identical(manifest$assets, request$assets) &&
    identical(manifest$source_decisions, decisions) && identical(manifest$independent_replay_status, "PASS") &&
    identical(manifest$information_cutoff_utc, paste0(request$origin, "T23:59:00Z")) &&
    identical(manifest$history_start, "1993-01-01") && identical(manifest$fitting_authorized, FALSE) &&
    identical(manifest$preparation, request$preparation) && identical(manifest$direct_settings, request$direct_settings) &&
    identical(manifest$nwm_binding, request$nwm_binding) &&
    identical(manifest$nwm_independent_readback, request$nwm_independent_readback),
    "Accepted V2 manifest does not bind this request")
  asset_names <- c("history", "weather", "nwm", "glofas")
  qoi_v2_need(is.list(request$assets) && setequal(names(request$assets), asset_names) &&
    !anyDuplicated(names(request$assets)), "Exactly four physical assets required")
  qoi_v2_need(setequal(names(request$preparation), c("recipe", "precip_transform", "scaling", "feature_preflight")),
    "Explicit supported preparation specification required")
  typed <- qoi_typed_options(request$preparation, request$direct_settings, request$origin)
  expected_ids <- list(history_precipitation = request$assets$history$sha256,
    history_soil = request$assets$history$sha256, forecast_weather = request$assets$weather$sha256,
    response_history = request$assets$history$sha256)
  physical_ids <- typed$preparation$feature_preflight$physical_source_identities
  qoi_v2_need(setequal(names(physical_ids), names(expected_ids)) &&
    identical(physical_ids[names(expected_ids)], expected_ids), "Feature profile physical identities differ")
  validation <- qoi_v2_validate_nwm_binding(request, manifest, decisions, cache)
  # Only this point admits physical reads. The unchanged source hold runs first.
  before <- lapply(request$assets[asset_names], qoi_checked)
  values <- lapply(before, readRDS)
  qoi_v2_physical_nwm(values$history, values$nwm, validation)
  values$history <- qoi_history_view(values$history, manifest$history_view, request$origin)
  common <- do.call(shared_inputs_prepare_mean_v3, c(list(history = values$history,
    weather_summary = values$weather, origin = request$origin, history_start = "1993-01-01", synthetic_fixture = FALSE),
    typed$preparation))
  products <- shared_inputs_attach_products_v2(common, values$nwm, values$glofas)
  qoi_v2_need(identical(lapply(request$assets[asset_names], qoi_checked), before), "Physical asset changed while loading")
  qoi_v2_recheck(cache)
  list(view = common, products = products, direct_settings = typed$direct_settings,
    qualification = list(kind = "qualified_origin_loader_v2_result", source_view = request$source_view,
      origin_manifest = request$origin_manifest, nwm_binding = request$nwm_binding,
      nwm_independent_readback = request$nwm_independent_readback,
      physical_release_accepted = TRUE, fitting_authorized = FALSE, loader_request_v2 = request))
}

qoi_v2_map_nine <- function(bundle, repo_root = getwd()) {
  fixture <- isTRUE(bundle$view$synthetic_fixture)
  if (fixture) {
    qoi_v2_need(length(bundle$view$calendar$state_dates) <= 64L, "Synthetic mapping is limited to 64 states")
  } else {
    qoi_v2_need(identical(bundle$qualification$kind, "qualified_origin_loader_v2_result") &&
      isTRUE(bundle$qualification$physical_release_accepted) && is.list(bundle$qualification$loader_request_v2),
      "Real V2 mapping must come from the V2 loader")
    fresh <- qoi_v2_load_origin(bundle$qualification$loader_request_v2, repo_root)
    qoi_v2_need(identical(bundle, fresh), "Prepared V2 bundle changed after qualified loading")
  }
  qoi_v2_need(identical(bundle$view$fit_inputs_ready, FALSE) && identical(bundle$view$fitting_authorized, FALSE),
    "Mapping cannot grant fitting permission")
  before <- serialize(bundle, NULL, version = 2L)
  ids <- as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
  rows <- lapply(ids, function(id) {
    mapped <- shared_model_inputs(bundle$view, bundle$products, id, bundle$direct_settings, repo_root)
    qoi_v2_need(identical(mapped$X, bundle$view$features$X_history) &&
      identical(mapped$X_future, bundle$view$features$X_future) &&
      isTRUE(mapped$direct_regression$forecast_direct_active) &&
      identical(mapped$binding$production_fitting_authorized, FALSE), "Shared mapping changed")
    binding <- mapped$binding; binding$state_dates <- binding$forecast_dates <- NULL
    list(variant = id, status = "PASS_INPUT_MAPPING_V2", binding = binding,
      historical_states = length(mapped$dates_hist), model_fits_started = 0L)
  })
  qoi_v2_need(identical(before, serialize(bundle, NULL, version = 2L)), "V2 mapping mutated inputs")
  list(kind = "qualified_origin_nine_no_fit_mapping_v2", rows = rows,
    synthetic_fixture = fixture, nwm_binding = bundle$qualification$nwm_binding,
    source_view = bundle$qualification$source_view, model_fits_started = 0L,
    real_origin_mappings_run = if (fixture) 0L else 9L, fitting_authorized = FALSE,
    source_adopted = FALSE, article_changed = FALSE)
}
