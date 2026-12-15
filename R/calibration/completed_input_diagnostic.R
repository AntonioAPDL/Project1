# Offline diagnostic reader for a completed numerical input release.
# Scientific source acceptance is deliberately not inferred here. This reader
# has no fitting route and only permits real-data diagnostic views from 2010.

completed_input_diagnostic <- function(release_path, repo_root = getwd()) {
  need <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
  need(requireNamespace("jsonlite", quietly = TRUE) && requireNamespace("digest", quietly = TRUE),
    "jsonlite and digest are required")
  read <- function(path) jsonlite::read_json(path, simplifyVector = FALSE)
  checked <- function(ref) {
    need(is.list(ref) && setequal(names(ref), c("path", "bytes", "sha256")) &&
      file.exists(ref$path) && !file.info(ref$path)$isdir && identical(Sys.readlink(ref$path), "") &&
      identical(normalizePath(ref$path), ref$path) && file.info(ref$path)$size == ref$bytes &&
      identical(digest::digest(file = ref$path, algo = "sha256"), ref$sha256), "Bound diagnostic input changed")
    ref$path
  }
  release <- read(release_path)
  need(identical(release$kind, "completed_shared_input_numerical_release_v1") &&
    release$origin_count == 51 && length(release$origins) == 51 &&
    all(vapply(c("source_adopted", "input_release_promoted", "fitting_authorized",
      "historical_availability_established"), function(k) identical(release[[k]], FALSE), TRUE)),
    "Require a numerical release with source and fitting decisions still held")
  for (ref in release$producer_sources) checked(ref)
  checked(release$observation_review); checked(release$observation_policy)
  source_view <- read(checked(release$source_evidence_view))
  need(identical(source_view$accepted_for_model_inputs, FALSE), "Diagnostic reader cannot adopt a source")
  gauge <- utils::read.csv(checked(release$gauge), stringsAsFactors = FALSE)
  weather <- utils::read.csv(checked(release$weather), stringsAsFactors = FALSE)
  need(nrow(gauge) == 10979L && nrow(weather) == 10951L &&
    !anyDuplicated(gauge$date) && !anyDuplicated(weather$date), "Unexpected shared calendar")
  catalog_ref <- release$gefs_held_overlay$base_catalog
  catalog <- read(checked(catalog_ref))
  checked(release$gefs_held_overlay$overlay)
  need(identical(release$gefs_held_overlay$technical_preview_only, TRUE), "Weather exception must remain held")
  fixed_path <- file.path(dirname(catalog_ref$path), "../weather_input_recovery_20261209_r01",
    "shared_mean_weather/continued_summaries/origin=2021-01-23/fixed_point.json")
  fixed_path <- normalizePath(fixed_path, mustWork = TRUE)
  checked(list(path = fixed_path, bytes = 826,
    sha256 = "33d0533a7d4c5e3afacb7b2500c6016e19399112037bb2ba571b97eb65c5151e"))
  fixed <- read(fixed_path)
  need(fixed$profile$cell$lat == 37 && fixed$profile$cell$lon == 238 &&
    fixed$soil$top_m == 0 && fixed$soil$bottom_m == .1 && fixed$soil$units == "m3/m3",
    "Retained fixed GEFS profile differs")
  fixed_hash <- digest::digest(file = fixed_path, algo = "sha256")
  engine <- new.env(parent = baseenv())
  engine$tail <- utils::tail
  for (file in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R", "shared_model_inputs.R"))
    sys.source(file.path(repo_root, "R/calibration", file), envir = engine)
  engine$.shared_inputs_v2_directory <- normalizePath(file.path(repo_root, "R/calibration"), mustWork = TRUE)
  cache <- new.env(parent = emptyenv())
  csv <- function(ref) {
    key <- ref$sha256
    if (!exists(key, cache, inherits = FALSE))
      assign(key, utils::read.csv(checked(ref), stringsAsFactors = FALSE), envir = cache)
    get(key, cache, inherits = FALSE)
  }
  scalar <- function(rows, key, type = character())
    vapply(rows, function(x) x[[key]], type)
  weather_summary <- function(origin) {
    spec <- engine$shared_mean_weather_v3_specification()
    indices <- unlist(catalog$views[[origin]]$forecast_rows, use.names = FALSE)
    need(length(indices) == 28 && !anyDuplicated(indices), "Missing forecast weather view")
    records <- catalog$records[indices + 1L]
    cores <- lapply(records, `[[`, "core")
    target <- as.character(as.Date(origin) + 1:28)
    need(identical(scalar(cores, "target_date", ""), target) &&
      all(scalar(cores, "weather_issue_date", "") == as.character(as.Date(origin)-1)) &&
      identical(scalar(cores, "day_start_lead_hours", 0), as.numeric(24*(1:28+1))),
      "Weather issue or target differs")
    days <- data.frame(study_origin = origin, weather_issue_date = as.character(as.Date(origin)-1),
      weather_cycle_hour_utc = 0L, target_date = target, forecast_day = 1:28,
      precip_mm = scalar(cores, "ppt_mm", 0), soil_m3_m3 = scalar(cores, "soil_m3_m3", 0),
      interval_start_utc = paste0(target, "T00:00:00Z"),
      interval_end_utc = paste0(as.Date(target)+1, "T00:00:00Z"),
      native_precip_intervals = 4L, native_soil_samples = 4L,
      first_native_endpoint_hours = 24L*(1:28+1L)+6L,
      last_native_endpoint_hours = 24L*(1:28+2L), soil_daily_statistic = "six_hour_right_endpoint_mean",
      time_contract = spec$time_contract, precip_numerical_bound_mm = scalar(cores, "ppt_numerical_bound_mm", 0),
      soil_numerical_bound_m3_m3 = scalar(cores, "soil_numerical_bound_m3_m3", 0))
    fields <- do.call(rbind, lapply(records, function(record) {
      need(length(record$native_fields) == 16, "Missing forecast native-field identities")
      do.call(rbind, lapply(record$native_fields, function(f)
        as.data.frame(f[spec$native_columns], stringsAsFactors = FALSE)))
    }))
    rownames(fields) <- NULL
    # The rule hash names this projection of inherited conditional bounds.
    # Its source is the immutable catalog; no bound is forecast uncertainty.
    rule <- digest::digest(file = file.path(repo_root, "R/calibration/completed_input_diagnostic.R"), algo = "sha256")
    list(schema_version = 1L, kind = spec$kind, definition = spec$definition,
      precision = list(kind = spec$precision_kind, bound_reference = spec$bound_reference,
        rule_sha256 = rule, assumptions = c(
          "Inherit source-bound conditional forecast envelopes unchanged from the completed native catalog",
          "Same30 decoded nonnegative perturbed members; normal-range float32 producer scenario",
          "At-most-one-bin provider-mean quantization; actual historical algorithm and participation unproven",
          "Numerical discrepancy only; no weather forecast uncertainty or posterior variance")),
      provenance = list(source_inventory_sha256 = catalog$scope$sha256,
        native_qualification_sha256 = catalog_ref$sha256, fixed_point_sha256 = fixed_hash,
        native_fields = fields[, spec$native_columns]), days = days[, spec$daily_columns])
  }
  view <- function(origin, diagnostic_start = "2010-01-01", recipe = "ppt_soil",
      antecedent_days = 3L, initial_lag = NULL, precip_transform = "log1p", scaling = "zscore") {
    need(is.character(origin) && length(origin) == 1 && origin %in% names(release$origins), "Unknown origin")
    need(length(diagnostic_start) == 1 && as.Date(diagnostic_start) >= as.Date("2010-01-01") &&
      as.Date(diagnostic_start) <= as.Date(origin), "Only explicit 2010-or-later real-data diagnostics are permitted")
    meta <- release$origins[[origin]]
    dates <- as.character(seq(as.Date(diagnostic_start), as.Date(origin), by = "day"))
    g <- gauge[match(dates, gauge$date), ]; w <- weather[match(dates, weather$date), ]
    need(identical(g$date, dates) && identical(w$date, dates), "Daily diagnostic history incomplete")
    observed <- g$gauge_observed & dates < origin
    history <- data.frame(date = dates, ppt_mm = w$ppt_mm, soil_m3_m3 = w$soil_m3_m3,
      gauge_cms = ifelse(observed, g$gauge_cms, NA_real_), gauge_observed = observed)
    for (source in c("nwm", "glofas")) {
      input <- csv(meta$hydrological_sources[[source]]$history)
      need(!anyDuplicated(input$date), "Duplicate historical product date")
      values <- as.numeric(input$value[match(dates, input$date)])
      need(all(is.finite(values)) && all(values >= 0), "Missing numerical product-history support")
      history[[paste0(source, "_cms")]] <- values
      history[[paste0(source, "_observed")]] <- TRUE
    }
    prepared <- engine$shared_inputs_prepare_mean_v3(history, weather_summary(origin), origin,
      diagnostic_start = diagnostic_start, recipe = recipe, antecedent_days = antecedent_days,
      initial_lag = initial_lag, precip_transform = precip_transform, scaling = scaling)
    products <- engine$shared_inputs_attach_products_v2(prepared,
      csv(meta$hydrological_sources$nwm$forecast), csv(meta$hydrological_sources$glofas$forecast))
    list(view = prepared, products = products, source_release = release,
      scientific_sources_accepted = FALSE, fitting_authorized = FALSE)
  }
  list(view = view, map = function(input, variant, direct_settings)
    engine$shared_model_inputs(input$view, input$products, variant, direct_settings, repo_root = repo_root),
    weather_summary = weather_summary, origins = names(release$origins), release = release,
    fixed_point_sha256 = fixed_hash, fitting_authorized = FALSE)
}
