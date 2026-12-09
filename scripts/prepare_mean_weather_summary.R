#!/usr/bin/env Rscript
# Offline producer-to-reader bridge. No history, responses, products or fits.

mws_require <- function(ok, reason) if (!isTRUE(ok)) stop(reason, call. = FALSE)
mws_identity <- function(path) {
  mws_require(is.character(path) && length(path) == 1L && file.exists(path) &&
    !isTRUE(file.info(path)$isdir) && identical(Sys.readlink(path), ""), "Bound regular local file required")
  list(path = normalizePath(path, mustWork = TRUE), bytes = unname(file.info(path)$size),
    sha256 = digest::digest(file = path, algo = "sha256"))
}
mws_checked <- function(ref) {
  mws_require(is.list(ref) && all(c("path", "bytes", "sha256") %in% names(ref)), "File identity required")
  actual <- mws_identity(ref$path)
  mws_require(identical(actual$path, ref$path) && actual$bytes == ref$bytes &&
    identical(actual$sha256, ref$sha256), "Bound file identity changed")
  actual
}
mws_read <- function(path) jsonlite::read_json(path, simplifyVector = FALSE)
mws_same_identity <- function(a, b) is.list(a) && is.list(b) && identical(a$path, b$path) &&
  identical(a$sha256, b$sha256) && isTRUE(a$bytes == b$bytes)
mws_false <- function(record) {
  fields <- c("source_adopted", "fitting_authorized", "original_contract_changed",
    "actual_historical_algorithm_proven", "actual_all30_participation_proven", "member_level_paths_reconstructed")
  mws_require(all(vapply(fields, function(key) identical(record[[key]], FALSE), TRUE)) &&
    is.numeric(record$model_fits_started) && length(record$model_fits_started) == 1L &&
    record$model_fits_started == 0, "Producer source/fitting/capability flags must remain false")
}
mws_receipt <- function(evidence, url, start = NULL, end = NULL, archive = NULL) {
  mws_checked(evidence$payload); mws_checked(evidence$receipt)
  value <- mws_read(evidence$receipt$path)
  mws_require(identical(value$request$url, url) && identical(value$request$byte_start, start) &&
    identical(value$request$byte_end, end) && identical(value$payload, evidence$payload),
    "Native/cache receipt request or payload differs")
  if (!is.null(evidence$linked_receipt)) {
    mws_checked(evidence$linked_receipt)
    mws_require(identical(mws_read(evidence$linked_receipt$path), value), "Linked receipt differs from original")
  }
  if (!is.null(start)) mws_require(evidence$payload$bytes == end-start+1, "Native byte range differs")
  if (!is.null(archive)) {
    mws_require(identical(value$archive_object, archive) &&
      identical(value$headers$etag, archive$etag), "Receipt archive object differs from bound inventory")
    stamp <- as.POSIXct(value$headers$last_modified, format = "%a, %d %b %Y %H:%M:%S GMT", tz = "UTC")
    inventory_stamp <- as.POSIXct(archive$last_modified, format = "%Y-%m-%dT%H:%M:%OSZ", tz = "UTC")
    mws_require(!is.na(stamp) && !is.na(inventory_stamp) && stamp == inventory_stamp,
      "Receipt last-modified timestamp differs from bound inventory")
    if (!is.null(start)) mws_require(identical(value$headers$content_range,
      sprintf("bytes %.0f-%.0f/%.0f", start, end, archive$size)) && end < archive$size,
      "Receipt content range differs from bound archive object") else
      mws_require(evidence$payload$bytes == archive$size, "Index length differs from bound archive object")
  }
  value
}
mws_native <- function(field, task, archive) {
  d <- field$decoded; metadata <- d$metadata; variable <- field$variable
  role <- if (task$role == "provider_mean") "provider_perturbed_mean" else "control"
  mws_require(variable %in% c("SOILW", "APCP") && identical(d$role, role) &&
    identical(d$variable, variable) && identical(d$issue_date, task$issue) && d$lead_hours == task$lead &&
    identical(d$source_recipe_adopted, FALSE) && identical(d$actual_all30_participation_proven, FALSE),
    "Decoded native role/issue/lead/capability differs")
  geometry <- list(Ni = 720, Nj = 361, latitudeOfFirstGridPointInDegrees = 90,
    longitudeOfFirstGridPointInDegrees = 0, iDirectionIncrementInDegrees = .5,
    jDirectionIncrementInDegrees = .5, iScansNegatively = 0, jScansPositively = 0,
    jPointsAreConsecutive = 0, alternativeRowScanning = 0)
  expected <- c(list(edition = 2, centre = "kwbc", subCentre = 2, generatingProcessIdentifier = 107,
    typeOfGeneratingProcess = 4, productionStatusOfProcessedData = 0,
    numberOfForecastsInEnsemble = 30, numberOfPoints = 259920, gridType = "regular_ll",
    bitmapPresent = metadata$bitmapPresent), geometry)
  mws_require(all(vapply(names(expected), function(key) isTRUE(all.equal(metadata[[key]], expected[[key]],
    tolerance = 0, check.attributes = FALSE)), TRUE)) && metadata$bitmapPresent %in% c(0, 1),
    "Decoded native source/grid/count differs")
  mws_require(identical(d$grid_identity[sort(names(geometry))], metadata[sort(names(geometry))]) &&
    identical(metadata$shortName, if (variable == "SOILW") "soilw" else "tp"),
    "Decoded physical parameter or recorded geometry differs")
  valid <- as.POSIXct(paste0(task$issue, " 00:00:00"), tz = "UTC") + 3600*task$lead
  pdt <- if (role == "provider_perturbed_mean") if (variable == "SOILW") 2 else 12 else if (variable == "SOILW") 1 else 11
  mws_require(metadata$productDefinitionTemplateNumber == pdt && metadata$dataTime == 0 &&
    metadata$dataDate == as.numeric(gsub("-", "", task$issue)) && metadata$stepUnits == 1 &&
    metadata$validityDate == as.numeric(format(valid, "%Y%m%d", tz = "UTC")) &&
    metadata$validityTime == as.numeric(format(valid, "%H%M", tz = "UTC")) &&
    metadata$endStep == task$lead && d$end_step_hours == task$lead,
    "Decoded native template or time differs")
  if (role == "provider_perturbed_mean") mws_require(is.null(d$member) && metadata$derivedForecast == 0,
    "Provider mean must be unweighted without an invented member") else
    mws_require(d$member == 0 && metadata$perturbationNumber == 0 && metadata$typeOfEnsembleForecast == 1 &&
      identical(metadata$typeOfProcessedData, "cf"),
      "Corresponding native control required")
  mws_require(is.numeric(d$value) && length(d$value) == 1L && is.finite(d$value) && d$value >= 0,
    "Finite nonnegative decoded physical value required")
  if (variable == "SOILW") {
    mws_require(d$value <= 1 && identical(d$physical_units, "m3/m3") &&
      identical(d$surface$type, "depth_layer") && d$surface$top_m == 0 && d$surface$bottom_m == .1 &&
      identical(metadata$typeOfLevel, "depthBelowLandLayer") && metadata$typeOfFirstFixedSurface == 106 &&
      metadata$typeOfSecondFixedSurface == 106 && identical(metadata$unitsOfFirstFixedSurface, "m") &&
      identical(metadata$unitsOfSecondFixedSurface, "m") &&
      metadata$scaledValueOfFirstFixedSurface*10^(-metadata$scaleFactorOfFirstFixedSurface) == 0 &&
      metadata$scaledValueOfSecondFixedSurface*10^(-metadata$scaleFactorOfSecondFixedSurface) == .1 &&
      metadata$units %in% c("Proportion", "m**3 m**-3", "m3/m3") &&
      d$start_step_hours == task$lead && metadata$startStep == task$lead &&
      identical(metadata$stepType, "instant"), "Soil depth/units/instantaneous operator differs")
  } else mws_require(identical(d$physical_units, "mm") && identical(d$surface$type, "surface") &&
    identical(metadata$typeOfLevel, "surface") && metadata$typeOfFirstFixedSurface == 1 &&
    metadata$typeOfSecondFixedSurface == 255 && metadata$units %in% c("kg m**-2", "kg m-2", "mm") &&
    d$start_step_hours == task$lead-6 && metadata$startStep == task$lead-6 &&
    identical(metadata$stepType, "accum") && metadata$lengthOfTimeRange == 6 &&
    metadata$numberOfTimeRange == 1 && metadata$numberOfMissingInStatisticalProcess == 0 &&
    metadata$typeOfStatisticalProcessing == 1 && metadata$indicatorOfUnitForTimeRange == 1,
    "Precipitation units or six-hour accumulation differs")
  mws_require(d$cell$lat == 37 && d$cell$lon == 238 && d$cell$index == 76796 &&
    is.character(d$grid_section_md5) && grepl("^[0-9a-f]{32}$", d$grid_section_md5),
    "Fixed GEFS point/grid identity differs")
  receipt <- mws_receipt(field$evidence, task$url, field$range$start, field$range$end, archive)
  mws_require(identical(d$message_sha256, field$evidence$payload$sha256) &&
    d$message_bytes == field$evidence$payload$bytes && identical(field$range$short_name, variable),
    "Decoded native message identity differs from retained bytes")
  list(decoded = d, receipt = receipt,
    profile = list(cell = d$cell, grid_identity = d$grid_identity, grid_section_md5 = d$grid_section_md5))
}

prepare_mean_weather_summary <- function(completion_path, manifest_path, output_dir, repo_root) {
  converter_original <- mws_identity(file.path(repo_root, "scripts/prepare_mean_weather_summary.R"))
  invoked <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
  converter_id <- if (length(invoked) == 1L && basename(invoked) == "prepare_mean_weather_summary.R")
    mws_identity(invoked) else converter_original
  mws_require(identical(converter_id$sha256, converter_original$sha256), "Executed converter differs from bound repository source")
  completion_id <- mws_identity(completion_path); manifest_id <- mws_identity(manifest_path)
  completion <- mws_read(completion_path); manifest <- mws_read(manifest_path)
  mws_require(identical(completion$kind, "gefs_future_mean_origin_candidate") &&
    identical(completion$status, "complete") && mws_same_identity(completion$manifest, manifest_id) &&
    completion$mean_control_parents == 224 && completion$native_fields == 448 && completion$daily_rows == 28,
    "Complete identity-bound future origin required")
  mws_false(completion); mws_false(manifest)
  mws_require(identical(completion$source_eligibility, "UNRESOLVED") &&
    identical(completion$first_publication_proven, FALSE) && identical(manifest$first_publication_proven, FALSE) &&
    identical(manifest$kind, "gefs_future_mean_candidate_campaign") && manifest$historical_requests == 0,
    "Numerical candidate cannot claim historical/source eligibility")
  for (pair in manifest$sources) { mws_checked(pair$original); mws_checked(pair$frozen) }
  mws_checked(completion$producer_source)
  mws_require(any(vapply(manifest$sources, function(pair) identical(pair$frozen, completion$producer_source), TRUE)) &&
    basename(completion$producer_source$path) == "collect_gefs_mean_future.py", "Producer is outside frozen source closure")
  mws_checked(manifest$catalogue); mws_checked(completion$daily_means); mws_checked(completion$native_provenance)
  origin <- as.Date(completion$origin)
  mws_require(length(origin) == 1L && !is.na(origin) && identical(as.character(origin), completion$origin), "One valid origin required")
  issue <- as.character(origin-1)
  catalogue <- mws_read(manifest$catalogue$path)$catalogue
  inventory <- Filter(function(x) identical(x$origin, completion$origin), catalogue)
  mws_require(length(inventory) == 1L && is.list(inventory[[1L]]$objects),
    "Exactly one bound object inventory required for origin")
  objects <- inventory[[1L]]$objects
  provenance <- mws_read(completion$native_provenance$path); mws_false(provenance)
  mws_require(identical(provenance$origin, completion$origin) &&
    identical(provenance$discrepancy_bounds, "conditional_unobserved_decoded31_envelopes;not_forecast_uncertainty"),
    "Explicit conditional discrepancy semantics required")
  expected <- Filter(function(task) identical(task$origin, completion$origin), manifest$tasks)
  desired <- expand.grid(lead = seq(54, 720, 6), role = c("provider_mean", "control"), stringsAsFactors = FALSE)
  mws_require(length(expected) == 224L && identical(vapply(expected, function(x) paste(x$lead, x$role), ""),
    paste(desired$lead, desired$role)), "Exact complete distinct role/lead task set required")
  records <- provenance$records
  mws_require(length(expected) == 224L && length(records) == 224L &&
    identical(lapply(records, `[[`, "task"), expected), "Complete ordered origin task calendar required")
  native <- list(); decoded <- list(); profiles <- list(); n <- 0L
  for (record in records) {
    task <- record$task
    stem <- if (task$role == "provider_mean") "geavg" else "gec00"
    key <- sprintf("gefs.%s/00/atmos/pgrb2ap5/%s.t00z.pgrb2a.0p50.f%03d", gsub("-", "", issue), stem, task$lead)
    day <- (task$lead-54)/24 %/% 1+1
    mws_require(task$role %in% c("provider_mean", "control") && identical(task$issue, issue) &&
      task$lead %in% seq(54, 720, 6) && identical(task$key, key) &&
      identical(task$url, paste0("https://noaa-gefs-pds.s3.amazonaws.com/", key)) &&
      identical(task$target_day, as.character(origin+day)), "Exact issue/role/lead/target task required")
    mws_require(!is.null(objects[[task$key]]) && !is.null(objects[[paste0(task$key, ".idx")]]),
      "Every parent and index must be in bound catalogue")
    mws_receipt(record$index$evidence, paste0(task$url, ".idx"), archive = objects[[paste0(task$key, ".idx")]])
    mws_require(length(record$fields) == 2L &&
      setequal(vapply(record$fields, `[[`, "", "variable"), c("SOILW", "APCP")), "Two unique native variables required")
    for (field in record$fields) {
      checked <- mws_native(field, task, objects[[task$key]]); n <- n+1L; d <- checked$decoded
      profiles[[n]] <- checked$profile
      native[[n]] <- data.frame(target_date = task$target_day, lead_hours = task$lead,
        variable = field$variable, role = d$role, native_perturbed_count = d$metadata$numberOfForecastsInEnsemble,
        message_sha256 = d$message_sha256)
      decoded[[paste(task$lead, task$role, field$variable, sep = "|")]] <- d
    }
  }
  mws_require(n == 448L && all(vapply(profiles, identical, TRUE, profiles[[1L]])), "All 448 fields require one fixed native point/grid")
  columns <- c("date", "ppt_mm", "soil_m3_m3", "ppt_conditional_bound_mm", "soil_conditional_bound_m3_m3",
    "nominal_ensemble_count", "actual_all30_participation_proven", "observed_member_comparison", "source_adopted")
  header <- names(utils::read.csv(completion$daily_means$path, nrows = 0, check.names = FALSE))
  mws_require(all(columns %in% header), "Producer daily columns required")
  classes <- stats::setNames(rep("NULL", length(header)), header)
  classes[columns] <- c("character", rep("numeric", 5), rep("character", 3))
  daily <- utils::read.csv(completion$daily_means$path, colClasses = classes, check.names = FALSE)
  mws_require(nrow(daily) == 28L && identical(daily$date, as.character(origin+1:28)) &&
    all(daily$nominal_ensemble_count == 31) && all(vapply(daily[columns[7:9]], function(x)
      all(x %in% c("False", "FALSE")), TRUE)), "Complete daily calendar with unqualified capability flags required")
  mws_require(all(is.finite(as.matrix(daily[, columns[2:6]]))) && all(daily$ppt_mm >= 0) &&
    all(daily$soil_m3_m3 >= 0 & daily$soil_m3_m3 <= 1) &&
    all(daily$ppt_conditional_bound_mm >= 0) && all(daily$soil_conditional_bound_m3_m3 >= 0),
    "Finite physical values and nonnegative numerical discrepancy bounds required")
  # Independent scalar reconstruction of the producer's physical daily values.
  for (day in 1:28) for (variable in c("SOILW", "APCP")) {
    leads <- seq(48+24*(day-1)+6, 48+24*(day-1)+24, 6)
    values <- vapply(leads, function(lead) {
      mean <- decoded[[paste(lead, "provider_mean", variable, sep = "|")]]$value
      control <- decoded[[paste(lead, "control", variable, sep = "|")]]$value
      (30*mean+control)/31
    }, 0)
    value <- sum(rev(values))/(if (variable == "SOILW") 4 else 1)
    column <- if (variable == "SOILW") "soil_m3_m3" else "ppt_mm"
    allowance <- 128*.Machine$double.eps*max(1, abs(value))
    mws_require(abs(value-daily[[column]][day]) <= allowance, "Daily physical reconstruction differs from bound producer table")
    # Independent double-precision replay checks the reported conditional rule;
    # it does not establish the historical float32 producer assumptions.
    u <- 2^-24; gamma <- 29*u/(1-29*u)
    alpha <- max((1+u)^3*(1+gamma)/(1-gamma)-1, 1-(1-u)^3*(1-gamma)/(1+gamma))
    bounds <- vapply(leads, function(lead) {
      d <- decoded[[paste(lead, "provider_mean", variable, sep = "|")]]
      encoding <- d$encoding_bound$absolute_bound
      mws_require(is.numeric(encoding) && length(encoding) == 1L && is.finite(encoding) && encoding >= 0 &&
        identical(d$encoding_bound$method, "full_integer_quantization_bin_plus_scaled_reference_error"),
        "Explicit supported numerical encoding bound required")
      (30/31)*(encoding+alpha*d$value)/(1-alpha)
    }, 0)
    bound <- sum(rev(bounds))/(if (variable == "SOILW") 4 else 1)
    bound_column <- if (variable == "SOILW") "soil_conditional_bound_m3_m3" else "ppt_conditional_bound_mm"
    mws_require(abs(bound-daily[[bound_column]][day]) <= 256*.Machine$double.eps*max(1, abs(bound)),
      "Daily conditional numerical bound differs from producer rule")
  }
  validator_path <- file.path(repo_root, "R/calibration/shared_inputs_v2.R")
  validator_id <- mws_identity(validator_path); owner <- new.env(parent = baseenv())
  sys.source(validator_path, envir = owner); spec <- owner$shared_mean_weather_v3_specification()
  mws_require(!dir.exists(output_dir) && !file.exists(output_dir), "Use a new exclusive output directory")
  mws_require(dir.create(output_dir, recursive = FALSE, showWarnings = FALSE), "Cannot exclusively create output directory")
  fixed <- list(kind = "gefs_mean_control_fixed_native_profile", profile = profiles[[1L]],
    soil = list(top_m = 0, bottom_m = .1, units = "m3/m3", statistic = "six_hour_right_endpoint_mean"),
    precipitation = list(units = "mm", statistic = "sum_four_disjoint_six_hour_accumulations"))
  fixed_path <- file.path(output_dir, "fixed_point.json")
  jsonlite::write_json(fixed, fixed_path, auto_unbox = TRUE, pretty = TRUE, digits = 17)
  fixed_id <- mws_identity(fixed_path)
  days <- data.frame(study_origin = completion$origin, weather_issue_date = issue, weather_cycle_hour_utc = 0L,
    target_date = daily$date, forecast_day = 1:28, precip_mm = daily$ppt_mm, soil_m3_m3 = daily$soil_m3_m3,
    interval_start_utc = paste0(daily$date, "T00:00:00Z"), interval_end_utc = paste0(origin+2:29, "T00:00:00Z"),
    native_precip_intervals = 4L, native_soil_samples = 4L, first_native_endpoint_hours = 24L*(2:29)+6L,
    last_native_endpoint_hours = 24L*(3:30), soil_daily_statistic = "six_hour_right_endpoint_mean",
    time_contract = spec$time_contract, precip_numerical_bound_mm = daily$ppt_conditional_bound_mm,
    soil_numerical_bound_m3_m3 = daily$soil_conditional_bound_m3_m3)
  summary <- list(schema_version = spec$schema_version, kind = spec$kind, definition = spec$definition,
    precision = list(kind = spec$precision_kind, bound_reference = spec$bound_reference,
      rule_sha256 = completion$producer_source$sha256,
      assumptions = c("Same30 decoded nonnegative perturbed members; normal-range float32 producer scenario",
        "At-most-one-bin provider-mean quantization; actual historical algorithm and participation unproven",
        "Numerical discrepancy envelope only; no weather forecast uncertainty or posterior variance")),
    provenance = list(source_inventory_sha256 = manifest$catalogue$sha256,
      native_qualification_sha256 = completion_id$sha256, fixed_point_sha256 = fixed_id$sha256,
      native_fields = do.call(rbind, native)), days = days)
  validated <- owner$shared_inputs_mean_weather_v3(summary, origin)
  summary$days <- validated$summary; summary$provenance <- validated$representation$provenance
  rds_path <- file.path(output_dir, "weather_summary.rds"); saveRDS(summary, rds_path, compress = "gzip")
  mws_require(identical(readRDS(rds_path), summary), "Typed summary RDS roundtrip differs")
  mws_require(identical(mws_identity(completion_path), completion_id) &&
    identical(mws_identity(manifest_path), manifest_id), "Producer changed during conversion")
  for (ref in c(list(completion$producer_source, completion$daily_means, completion$native_provenance,
      manifest$catalogue, validator_id, converter_id, converter_original),
      unlist(lapply(manifest$sources, function(pair) list(pair$original, pair$frozen)), recursive = FALSE)))
    mws_checked(ref)
  receipt <- list(kind = "shared_mean_weather_summary_preparation", status = "prepared_unqualified",
    completion = completion_id, manifest = manifest_id, producer_source = completion$producer_source,
    daily_means = completion$daily_means, native_provenance = completion$native_provenance,
    catalogue = manifest$catalogue, validator = validator_id, fixed_point = fixed_id,
    converter = converter_id, converter_repository_source = converter_original,
    weather_summary = mws_identity(rds_path), daily_rows = 28L, native_field_references = 448L,
    representation_identity_sha256 = digest::digest(list(representation = validated$representation,
      summary = validated$summary), algo = "sha256", serializeVersion = 2L),
    native_decoding_repeated = FALSE, conditional_bounds_are_forecast_uncertainty = FALSE,
    source_adopted = FALSE, source_editions_qualified = FALSE, historical_availability_qualified = FALSE,
    fitting_authorized = FALSE, model_fits_started = 0L, history_or_response_columns_read = FALSE,
    network_requests = 0L)
  lineage <- receipt[c("completion", "manifest", "producer_source", "daily_means", "native_provenance",
    "catalogue", "validator", "converter", "converter_repository_source", "fixed_point", "weather_summary")]
  jsonlite::write_json(lineage, file.path(output_dir, "lineage.json"), auto_unbox = TRUE,
    pretty = TRUE, digits = 17)
  receipt$lineage <- mws_identity(file.path(output_dir, "lineage.json"))
  jsonlite::write_json(receipt, file.path(output_dir, "validation_receipt.json"), auto_unbox = TRUE,
    pretty = TRUE, digits = 17, null = "null")
  for (path in list.files(output_dir, full.names = TRUE)) Sys.chmod(path, mode = "0444")
  receipt
}

mws_main <- function(args = commandArgs(trailingOnly = TRUE)) {
  mws_require(length(args) == 8L && identical(args[c(1, 3, 5, 7)],
    c("--completion", "--manifest", "--output-dir", "--repo-root")),
    "Usage: --completion FILE --manifest FILE --output-dir NEW --repo-root REPOSITORY")
  value <- prepare_mean_weather_summary(args[2], args[4], args[6], args[8])
  cat(value$status, "; daily rows: 28; native references: 448; fits: 0\n")
  invisible(value)
}
if (sys.nframe() == 0L) mws_main()
