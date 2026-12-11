# Source-aware input loading and no-fit mapping. Sourcing performs no I/O.
qoi_require <- function(ok, reason) if (!isTRUE(ok)) stop(reason, call. = FALSE)
qoi_names <- function(x) {
  if (is.list(x)) {
    if (!is.null(names(x))) qoi_require(!anyDuplicated(names(x)), "Duplicate document keys")
    invisible(lapply(x, qoi_names))
  }
  invisible(x)
}
qoi_identity <- function(path, maximum = 32 * 1024^2) {
  qoi_require(is.character(path) && length(path) == 1L && startsWith(path, "/") &&
    file.exists(path) && !dir.exists(path) && identical(Sys.readlink(path), ""), "Absolute regular evidence required")
  qoi_require(identical(normalizePath(path, mustWork = TRUE), path), "Canonical evidence path required")
  size <- unname(file.info(path)$size)
  qoi_require(is.finite(size) && size <= maximum, "Evidence exceeds loader bound")
  list(path = path, bytes = size, sha256 = digest::digest(file = path, algo = "sha256"))
}
qoi_checked <- function(ref, maximum = 32 * 1024^2) {
  qoi_require(is.list(ref) && setequal(names(ref), c("path", "bytes", "sha256")) &&
    !anyDuplicated(names(ref)), "Exact evidence reference required")
  actual <- qoi_identity(ref$path, maximum)
  qoi_require(identical(actual$path, ref$path) && actual$bytes == ref$bytes &&
    identical(actual$sha256, ref$sha256), "Evidence identity changed")
  ref$path
}
qoi_json <- function(ref) {
  path <- qoi_checked(ref, 2 * 1024^2)
  value <- jsonlite::fromJSON(path, simplifyVector = FALSE)
  qoi_names(value); value
}
qoi_source_disposition <- function(view, recipe, origin) {
  qoi_names(view)
  qoi_require(identical(view$kind, "scoped_source_evidence_view_v1") && view$schema_version == 1,
    "Explicit scoped source view required")
  qoi_require(is.character(recipe) && length(recipe) == 1L && recipe %in% names(view$recipes), "Unknown source recipe")
  day <- tryCatch(as.Date(origin), error = function(e) as.Date(NA_character_))
  qoi_require(length(day) == 1L && !is.na(day) && identical(as.character(day), origin), "One ISO origin required")
  qoi_require(is.list(view$origin_roles) && origin %in% names(view$origin_roles), "Origin is not in the registered calendar")
  ids <- unlist(view$recipes[[recipe]]$required_profile_ids, use.names = FALSE)
  qoi_require(is.character(ids) && length(ids) > 0L && !anyDuplicated(ids) &&
    all(ids %in% names(view$profiles)), "Complete named profile union required")
  fields <- c("physical_status", "attribution_status", "numerical_edition_status", "publication_status")
  rows <- lapply(ids, function(id) {
    p <- view$profiles[[id]]
    qoi_require(identical(p$profile_id, id) && all(c(fields, "provider_dataset_id", "native_field_id",
      "complete_consumed_support", "accepted_for_model_inputs") %in% names(p)), "Incomplete source profile")
    qoi_require(all(vapply(p[fields], function(x) is.character(x) && length(x) == 1L && nzchar(x), TRUE)),
      "Explicit scientific dispositions required")
    ready <- isTRUE(p$accepted_for_model_inputs) && isTRUE(p$complete_consumed_support) &&
      all(vapply(p[fields], identical, TRUE, "QUALIFIED"))
    list(profile_id = id, ready = ready, provider_dataset_id = p$provider_dataset_id,
      native_field_id = p$native_field_id, scientific_status = p[fields],
      complete_consumed_support = isTRUE(p$complete_consumed_support))
  })
  ready <- isTRUE(view$accepted_for_model_inputs) && identical(view$diagnostic_only, FALSE) &&
    all(vapply(rows, function(x) x$ready, TRUE))
  list(kind = "qualified_origin_source_inspection_v1", origin = origin, recipe = recipe,
    status = if (ready) "SCIENTIFIC_DECISIONS_REQUIRED" else "HOLD_SOURCE_QUALIFICATION",
    scientific_flags_ready = ready, profiles = rows, physical_assets_read = 0L,
    fitting_authorized = FALSE, model_fits_started = 0L)
}
qoi_validate_decisions <- function(view, recipe, origin) {
  ids <- unlist(view$recipes[[recipe]]$required_profile_ids, use.names = FALSE)
  refs <- view$accepted_source_decisions
  qoi_require(is.list(refs) && length(refs) == length(ids) && setequal(names(refs), ids),
    "Every consumed source needs an identity-bound accepted decision")
  for (id in ids) {
    p <- view$profiles[[id]]; d <- qoi_json(refs[[id]])
    qoi_require(identical(d$kind, "qualified_source_cohort_decision_v1") && d$schema_version == 1 &&
      identical(d$decision, "ACCEPTED") && isTRUE(d$root_review_approved) &&
      identical(d$profile_id, id) && identical(d$provider_dataset_id, p$provider_dataset_id) &&
      identical(d$native_field_id, p$native_field_id) &&
      origin %in% unlist(d$eligible_origins, use.names = FALSE) &&
      identical(d$fitting_authorized, FALSE), "Source decision scope differs")
    qoi_require(is.list(d$evidence_refs) && length(d$evidence_refs) > 0L, "Positive source evidence required")
    invisible(lapply(d$evidence_refs, qoi_checked))
  }
  invisible(refs)
}
qoi_typed_options <- function(preparation, direct, origin) {
  qoi_require(identical(preparation$recipe, "ppt_soil") && is.list(preparation$feature_preflight),
    "Loader v1 requires the no-carry-in ppt_soil profile with explicit preflight")
  profile <- preparation$feature_preflight
  names_expected <- c("history_precipitation", "history_soil", "forecast_precipitation", "forecast_soil")
  masks <- profile$source_eligibility_masks
  qoi_require(is.list(masks) && setequal(names(masks), names_expected) && !anyDuplicated(names(masks)),
    "All four source eligibility masks are required")
  n <- as.integer(as.Date(origin) - as.Date("1993-01-01")) + 1L
  for (key in names_expected) {
    bits <- masks[[key]]
    if (is.list(bits)) {
      qoi_require(all(vapply(bits, function(x) is.logical(x) && length(x) == 1L && !is.na(x), TRUE)),
        "Only literal JSON boolean eligibility values are permitted")
      bits <- unlist(bits, use.names = FALSE)
    }
    qoi_require(is.logical(bits) && !anyNA(bits) && length(bits) == if (startsWith(key, "history")) n else 28L,
      "Weather eligibility calendar differs")
    qoi_require(all(bits), "Ineligible consumed weather cannot enter regressors")
    masks[[key]] <- bits
  }
  profile$source_eligibility_masks <- masks; preparation$feature_preflight <- profile
  features <- direct$feature_names
  if (is.list(features)) {
    qoi_require(all(vapply(features, function(x) is.character(x) && length(x) == 1L && !is.na(x), TRUE)),
      "Explicit character direct feature names required")
    features <- unlist(features, use.names = FALSE)
  }
  qoi_require(is.character(features) && length(features) > 0L && !anyNA(features) &&
    all(nzchar(features)) && !anyDuplicated(features), "Distinct direct feature names required")
  direct$feature_names <- features
  list(preparation = preparation, direct_settings = direct)
}
qoi_history_view <- function(history, view, origin) {
  qoi_require(is.data.frame(history) && "date" %in% names(history) && is.list(view) &&
    identical(view$start, "1993-01-01") && identical(view$end, origin), "Explicit common-history selection required")
  all_dates <- shared_inputs_v2_dates(history$date, "Shared physical history")
  qoi_require(!anyDuplicated(all_dates) && !is.unsorted(all_dates), "Shared history dates must be ordered and unique")
  expected <- as.character(seq(as.Date(view$start), as.Date(origin), by = "day"))
  picked <- match(expected, history$date)
  qoi_require(!anyNA(picked), "Shared history lacks a required state date")
  history <- history[picked, , drop = FALSE]; rownames(history) <- NULL
  masks <- view$response_eligibility_masks
  qoi_require(is.list(masks) && setequal(names(masks), c("gauge", "nwm", "glofas")) &&
    !anyDuplicated(names(masks)), "Three source-specific historical information masks required")
  for (source in c("gauge", "nwm", "glofas")) {
    bits <- masks[[source]]
    if (is.list(bits)) {
      qoi_require(all(vapply(bits, function(x) is.logical(x) && length(x) == 1L && !is.na(x), TRUE)),
        "Response masks require literal JSON booleans")
      bits <- unlist(bits, use.names = FALSE)
    }
    qoi_require(is.logical(bits) && length(bits) == length(expected) && !anyNA(bits), "Response information calendar differs")
    if (source == "gauge") qoi_require(!tail(bits, 1L),
      "Gauge day T closes after the 23:59 UTC information deadline")
    quality <- history[[paste0(source, "_observed")]]
    qoi_require(is.logical(quality) && length(quality) == length(bits) && !anyNA(quality), "Shared response-quality masks required")
    final <- bits & quality
    history[[paste0(source, "_cms")]][!final] <- NA_real_
    history[[paste0(source, "_observed")]] <- final
  }
  history
}
qoi_load_origin <- function(request, repo_root = getwd()) {
  qoi_names(request)
  qoi_require(identical(request$kind, "qualified_origin_input_request_v1") && request$schema_version == 1,
    "Versioned origin input request required")
  view <- qoi_json(request$source_view)
  status <- qoi_source_disposition(view, request$source_recipe, request$origin)
  qoi_require(isTRUE(status$scientific_flags_ready), "HOLD_SOURCE_QUALIFICATION: physical assets were not opened")
  qoi_require(identical(request$study_role, view$origin_roles[[request$origin]]), "Registered study role differs")
  decisions <- qoi_validate_decisions(view, request$source_recipe, request$origin)
  manifest <- qoi_json(request$origin_manifest)
  asset_names <- c("history", "weather", "nwm", "glofas")
  qoi_require(identical(manifest$kind, "qualified_origin_information_view_v1") && manifest$schema_version == 1 &&
    isTRUE(manifest$root_review_approved) && identical(manifest$origin, request$origin) &&
    identical(manifest$study_role, request$study_role) && identical(manifest$source_view, request$source_view) &&
    identical(manifest$source_recipe, request$source_recipe) && identical(manifest$assets, request$assets) &&
    identical(manifest$source_decisions, decisions) && identical(manifest$independent_replay_status, "PASS") &&
    identical(manifest$information_cutoff_utc, paste0(request$origin, "T23:59:00Z")) &&
    identical(manifest$history_start, "1993-01-01") && identical(manifest$fitting_authorized, FALSE),
    "Accepted origin information view does not bind these inputs")
  qoi_require(setequal(names(request$assets), asset_names) && !anyDuplicated(names(request$assets)),
    "Exactly four physical input assets; verification is not a training asset")
  qoi_require(setequal(names(request$preparation), c("recipe", "precip_transform", "scaling", "feature_preflight")),
    "Explicit supported preparation specification required")
  qoi_require(identical(manifest$preparation, request$preparation), "Input-defining feature profile differs")
  typed <- qoi_typed_options(request$preparation, request$direct_settings, request$origin)
  physical_ids <- typed$preparation$feature_preflight$physical_source_identities
  expected_ids <- list(history_precipitation = request$assets$history$sha256,
    history_soil = request$assets$history$sha256, forecast_weather = request$assets$weather$sha256,
    response_history = request$assets$history$sha256)
  qoi_require(setequal(names(physical_ids), names(expected_ids)) &&
    identical(physical_ids[names(expected_ids)], expected_ids), "Feature source identities do not bind physical assets")
  # No user-supplied history start, fixture flag, zero-fill policy or fit flag.
  values <- lapply(request$assets[asset_names], function(ref) readRDS(qoi_checked(ref)))
  before <- lapply(request$assets[asset_names], qoi_checked)
  values$history <- qoi_history_view(values$history, manifest$history_view, request$origin)
  args <- c(list(history = values$history, weather_summary = values$weather, origin = request$origin,
    history_start = "1993-01-01", synthetic_fixture = FALSE), typed$preparation)
  common <- do.call(shared_inputs_prepare_mean_v3, args)
  products <- shared_inputs_attach_products_v2(common, values$nwm, values$glofas)
  qoi_require(identical(lapply(request$assets[asset_names], qoi_checked), before), "Input changed while loading")
  list(view = common, products = products, direct_settings = typed$direct_settings,
    qualification = list(source_view = request$source_view, origin_manifest = request$origin_manifest,
      physical_release_accepted = TRUE, fitting_authorized = FALSE, loader_request = request))
}
qoi_map_nine <- function(bundle, repo_root = getwd()) {
  qoi_require(isTRUE(bundle$view$synthetic_fixture) || isTRUE(bundle$qualification$physical_release_accepted),
    "Real mapping requires the accepted-source loader")
  if (isTRUE(bundle$view$synthetic_fixture)) qoi_require(length(bundle$view$calendar$state_dates) <= 64L,
    "Synthetic no-fit exercise is limited to 64 states")
  if (!isTRUE(bundle$view$synthetic_fixture)) {
    qoi_require(is.list(bundle$qualification$loader_request), "Real mapping must revalidate its loader request")
    fresh <- qoi_load_origin(bundle$qualification$loader_request, repo_root)
    qoi_require(identical(bundle$view, fresh$view) && identical(bundle$products, fresh$products) &&
      identical(bundle$direct_settings, fresh$direct_settings), "Prepared real bundle changed after qualified loading")
  }
  qoi_require(identical(bundle$view$fit_inputs_ready, FALSE) && identical(bundle$view$fitting_authorized, FALSE),
    "Input mapping cannot grant fitting permission")
  before <- serialize(list(bundle$view, bundle$products), NULL, version = 2L)
  calendar <- bundle$view$calendar
  calendar_ref <- list(history_start = head(calendar$state_dates, 1L), history_end = tail(calendar$state_dates, 1L),
    historical_states = length(calendar$state_dates), future_dates = calendar$forecast_dates,
    sha256 = digest::digest(calendar, algo = "sha256", serializeVersion = 2L))
  ids <- as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
  rows <- lapply(ids, function(id) {
    mapped <- shared_model_inputs(bundle$view, bundle$products, id, bundle$direct_settings, repo_root = repo_root)
    qoi_require(identical(mapped$X, bundle$view$features$X_history) &&
      identical(mapped$X_future, bundle$view$features$X_future) &&
      isTRUE(mapped$direct_regression$forecast_direct_active) &&
      identical(mapped$binding$production_fitting_authorized, FALSE), "Named mapping or direct regression changed")
    binding <- mapped$binding; binding$state_dates <- binding$forecast_dates <- NULL
    binding$common_calendar_sha256 <- calendar_ref$sha256
    list(variant = id, status = "PASS_INPUT_MAPPING", historical_states = length(mapped$dates_hist),
      features = colnames(mapped$X), binding = binding,
      matrix_constructor_checked = FALSE, model_fits_started = 0L)
  })
  qoi_require(identical(before, serialize(list(bundle$view, bundle$products), NULL, version = 2L)),
    "Mapping mutated the shared inputs")
  qualification <- bundle$qualification
  if (is.list(qualification$loader_request)) {
    qualification$loader_request_sha256 <- digest::digest(qualification$loader_request, algo = "sha256", serializeVersion = 2L)
    qualification$loader_request <- NULL
  }
  list(kind = "qualified_origin_nine_no_fit_mapping_v1", rows = rows, common_calendar = calendar_ref,
    qualification = qualification, direct_settings = bundle$direct_settings,
    synthetic_fixture = isTRUE(bundle$view$synthetic_fixture), model_fits_started = 0L,
    fitting_authorized = FALSE, article_changed = FALSE)
}
