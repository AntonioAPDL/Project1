source(testthat::test_path("..", "..", "scripts/prepare_mean_weather_summary.R"))

# Small ASCII fixture writer avoids the S4 scalar-dispatch cost of repeatedly
# serializing the 448-field nested metadata fixture. Production uses jsonlite.
mws_fixture_put <- function(value, path) {
  encode <- function(x) {
    if (is.null(x)) return("null")
    if (is.list(x)) {
      items <- vapply(x, encode, "")
      if (!is.null(names(x))) return(paste0("{", paste(paste0(encodeString(names(x), quote = '"'), ":", items), collapse = ","), "}"))
      return(paste0("[", paste(items, collapse = ","), "]"))
    }
    if (length(x) != 1L || is.na(x)) stop("One nonmissing fixture scalar required")
    if (is.character(x)) return(encodeString(x, quote = '"'))
    if (is.logical(x)) return(if (x) "true" else "false")
    if (is.numeric(x) && is.finite(x)) return(sprintf("%.17g", x))
    stop("Unsupported fixture type")
  }
  writeLines(encode(value), path, useBytes = TRUE)
  mws_identity(path)
}

# Typed producer fixtures only. These byte files are not GRIB and no native
# decoding, HTTP, historical source adoption or model fitting is performed.
mws_fixture_cache <- local({
  cached <- NULL
  function() {
    if (!is.null(cached)) return(cached)
    root <- tempfile("mean-weather-cache-"); dir.create(root)
    put <- mws_fixture_put
    flags <- list(source_adopted = FALSE, fitting_authorized = FALSE, original_contract_changed = FALSE,
      actual_historical_algorithm_proven = FALSE, actual_all30_participation_proven = FALSE,
      member_level_paths_reconstructed = FALSE, model_fits_started = 0L)
    origin <- as.Date("2021-01-23"); issue <- as.character(origin-1)
    geometry <- list(Ni = 720L, Nj = 361L, latitudeOfFirstGridPointInDegrees = 90L,
      longitudeOfFirstGridPointInDegrees = 0L, iDirectionIncrementInDegrees = .5,
      jDirectionIncrementInDegrees = .5, iScansNegatively = 0L, jScansPositively = 0L,
      jPointsAreConsecutive = 0L, alternativeRowScanning = 0L)
    tasks <- records <- objects <- list(); n <- 0L
    evidence <- function(label, url, archive, start = NULL) {
      body <- file.path(root, paste0(label, ".body")); writeChar(label, body, eos = NULL, useBytes = TRUE)
      payload <- mws_identity(body)
      end <- if (is.null(start)) NULL else start+payload$bytes-1
      if (is.null(start)) archive$size <- payload$bytes
      value <- list(request = list(url = url, byte_start = start, byte_end = end), archive_object = archive,
        headers = list(etag = archive$etag, last_modified = "Fri, 22 Jan 2021 03:00:00 GMT",
          content_range = if (is.null(start)) NULL else sprintf("bytes %.0f-%.0f/%.0f", start, end, archive$size)),
        payload = payload)
      receipt <- put(value, file.path(root, paste0(label, ".receipt.json")))
      list(evidence = list(payload = payload, receipt = receipt), archive = archive, end = end)
    }
    for (role in c("provider_mean", "control")) for (lead in seq(54L, 720L, 6L)) {
      n <- n+1L; day <- (lead-54L) %/% 24L+1L; stem <- if (role == "provider_mean") "geavg" else "gec00"
      key <- sprintf("gefs.20210122/00/atmos/pgrb2ap5/%s.t00z.pgrb2a.0p50.f%03d", stem, lead)
      task <- list(origin = as.character(origin), issue = issue, role = role, lead = lead,
        key = key, url = paste0("https://noaa-gefs-pds.s3.amazonaws.com/", key), target_day = as.character(origin+day))
      tasks[[n]] <- task
      archive <- list(size = 10000L, etag = paste0('"', sprintf("%032x", n), '"'), last_modified = "2021-01-22T03:00:00.000Z")
      index <- evidence(paste0(n, "-index"), paste0(task$url, ".idx"), archive)
      objects[[key]] <- archive; objects[[paste0(key, ".idx")]] <- index$archive
      fields <- list()
      for (i in 1:2) {
        variable <- c("SOILW", "APCP")[i]; soil <- variable == "SOILW"; mean <- role == "provider_mean"
        valid <- as.POSIXct(paste(issue, "00:00:00"), tz = "UTC")+lead*3600
        metadata <- c(list(edition = 2L, centre = "kwbc", subCentre = 2L, generatingProcessIdentifier = 107L,
          typeOfGeneratingProcess = 4L, productionStatusOfProcessedData = 0L,
          numberOfForecastsInEnsemble = 30L, numberOfPoints = 259920L, gridType = "regular_ll", bitmapPresent = 0L,
          productDefinitionTemplateNumber = if (mean) if (soil) 2L else 12L else if (soil) 1L else 11L,
          dataDate = 20210122L, dataTime = 0L, stepUnits = 1L,
          validityDate = as.integer(format(valid, "%Y%m%d", tz = "UTC")),
          validityTime = as.integer(format(valid, "%H%M", tz = "UTC")), endStep = lead,
          startStep = if (soil) lead else lead-6L, stepType = if (soil) "instant" else "accum",
          shortName = if (soil) "soilw" else "tp", typeOfProcessedData = if (mean) "pf" else "cf"), geometry)
        if (mean) metadata$derivedForecast <- 0L else {
          metadata$perturbationNumber <- 0L; metadata$typeOfEnsembleForecast <- 1L
        }
        if (soil) metadata <- c(metadata, list(typeOfLevel = "depthBelowLandLayer", typeOfFirstFixedSurface = 106L,
          typeOfSecondFixedSurface = 106L, unitsOfFirstFixedSurface = "m", unitsOfSecondFixedSurface = "m",
          scaleFactorOfFirstFixedSurface = 0L, scaleFactorOfSecondFixedSurface = 1L,
          scaledValueOfFirstFixedSurface = 0L, scaledValueOfSecondFixedSurface = 1L, units = "Proportion")) else
          metadata <- c(metadata, list(typeOfLevel = "surface", typeOfFirstFixedSurface = 1L,
            typeOfSecondFixedSurface = 255L, units = "kg m**-2", lengthOfTimeRange = 6L,
            numberOfTimeRange = 1L, numberOfMissingInStatisticalProcess = 0L,
            typeOfStatisticalProcessing = 1L, indicatorOfUnitForTimeRange = 1L))
        bytes <- evidence(paste(n, variable, sep = "-"), task$url, archive, (i-1)*100L)
        d <- list(role = if (mean) "provider_perturbed_mean" else "control", variable = variable,
          issue_date = issue, lead_hours = lead, start_step_hours = metadata$startStep, end_step_hours = lead,
          value = if (soil) .2+lead/1e5+if (mean) .001 else 0 else lead/100+if (mean) .01 else 0,
          physical_units = if (soil) "m3/m3" else "mm",
          surface = if (soil) list(type = "depth_layer", top_m = 0, bottom_m = .1) else list(type = "surface"),
          cell = list(lat = 37L, lon = 238L, index = 76796L), grid_identity = geometry,
          grid_section_md5 = paste(rep("a", 32), collapse = ""), metadata = metadata,
          encoding_bound = list(absolute_bound = if (soil) .00001 else .001,
            method = "full_integer_quantization_bin_plus_scaled_reference_error"),
          actual_all30_participation_proven = FALSE, source_recipe_adopted = FALSE,
          message_sha256 = bytes$evidence$payload$sha256, message_bytes = bytes$evidence$payload$bytes)
        if (!mean) d$member <- 0L
        fields[[i]] <- list(variable = variable, range = list(short_name = variable, start = (i-1)*100L, end = bytes$end),
          evidence = bytes$evidence, decoded = d)
      }
      records[[n]] <- list(task = task, index = list(evidence = index$evidence), fields = fields)
    }
    lookup <- unlist(lapply(records, function(record) lapply(record$fields, function(field)
      list(key = paste(record$task$lead, record$task$role, field$variable, sep = "|"), value = field$decoded))), recursive = FALSE)
    decoded <- stats::setNames(lapply(lookup, `[[`, "value"), vapply(lookup, `[[`, "", "key"))
    u <- 2^-24; gamma <- 29*u/(1-29*u)
    alpha <- max((1+u)^3*(1+gamma)/(1-gamma)-1, 1-(1-u)^3*(1-gamma)/(1+gamma))
    daily <- data.frame(date = as.character(origin+1:28), ppt_mm = NA_real_, soil_m3_m3 = NA_real_,
      ppt_conditional_bound_mm = NA_real_, soil_conditional_bound_m3_m3 = NA_real_, nominal_ensemble_count = 31L,
      actual_all30_participation_proven = "False", observed_member_comparison = "False", source_adopted = "False")
    for (day in 1:28) for (variable in c("SOILW", "APCP")) {
      values <- bounds <- numeric(4)
      for (i in 1:4) {
        lead <- 48+24*(day-1)+6*i
        mean <- decoded[[paste(lead, "provider_mean", variable, sep = "|")]]
        control <- decoded[[paste(lead, "control", variable, sep = "|")]]
        values[i] <- (30*mean$value+control$value)/31
        bounds[i] <- (30/31)*(mean$encoding_bound$absolute_bound+alpha*mean$value)/(1-alpha)
      }
      divisor <- if (variable == "SOILW") 4 else 1
      daily[[if (variable == "SOILW") "soil_m3_m3" else "ppt_mm"]][day] <- sum(values)/divisor
      daily[[if (variable == "SOILW") "soil_conditional_bound_m3_m3" else "ppt_conditional_bound_mm"]][day] <- sum(bounds)/divisor
    }
    cached <<- list(root = root, flags = flags, origin = as.character(origin), records = records, tasks = tasks,
      objects = objects, daily = daily)
    cached
  }
})

mws_fixture <- function(mutate = function(x) x) {
  x <- mutate(mws_fixture_cache()); root <- tempfile("mean-weather-convert-"); dir.create(root)
  put <- function(value, name) {
    mws_fixture_put(value, file.path(root, name))
  }
  producer <- file.path(root, "collect_gefs_mean_future.py"); writeLines("# synthetic frozen producer", producer)
  producer <- mws_identity(producer)
  catalogue <- put(list(catalogue = list(list(origin = x$origin, objects = x$objects))), "catalogue.json")
  manifest <- c(list(kind = "gefs_future_mean_candidate_campaign", first_publication_proven = FALSE,
    historical_requests = 0L, catalogue = catalogue, tasks = x$tasks,
    sources = list(list(original = producer, frozen = producer))), x$flags)
  manifest_id <- put(manifest, "manifest.json")
  provenance <- c(list(origin = x$origin, records = x$records,
    discrepancy_bounds = "conditional_unobserved_decoded31_envelopes;not_forecast_uncertainty"), x$flags)
  native_id <- put(provenance, "native_provenance.json")
  daily_path <- file.path(root, "daily_means.csv"); utils::write.csv(x$daily, daily_path, row.names = FALSE)
  completion <- c(list(kind = "gefs_future_mean_origin_candidate", status = "complete", origin = x$origin,
    mean_control_parents = 224L, native_fields = 448L, daily_rows = 28L, manifest = manifest_id,
    producer_source = producer, daily_means = mws_identity(daily_path), native_provenance = native_id,
    source_eligibility = "UNRESOLVED", first_publication_proven = FALSE), x$flags)
  completion_id <- put(completion, "completion.json")
  list(root = root, completion = completion_id$path, manifest = manifest_id$path, output = file.path(root, "prepared"),
    repo = normalizePath(testthat::test_path("..", "..")))
}
mws_run <- function(x) prepare_mean_weather_summary(x$completion, x$manifest, x$output, x$repo)

testthat::test_that("complete producer evidence converts to a typed 28-day scalar summary with retained lineage", {
  x <- mws_fixture(); result <- mws_run(x)
  summary <- readRDS(file.path(x$output, "weather_summary.rds"))
  testthat::expect_identical(result$status, "prepared_unqualified")
  testthat::expect_identical(result$daily_rows, 28L)
  testthat::expect_identical(result$native_field_references, 448L)
  testthat::expect_equal(nrow(summary$days), 28L)
  testthat::expect_equal(nrow(summary$provenance$native_fields), 448L)
  testthat::expect_false(any(grepl("member_", names(summary$days))))
  testthat::expect_identical(summary$provenance$fixed_point_sha256, mws_identity(file.path(x$output, "fixed_point.json"))$sha256)
  testthat::expect_identical(summary$precision$rule_sha256, result$producer_source$sha256)
  testthat::expect_identical(summary$provenance$source_inventory_sha256, result$catalogue$sha256)
  testthat::expect_false(result$source_adopted); testthat::expect_false(result$fitting_authorized)
  testthat::expect_false(result$conditional_bounds_are_forecast_uncertainty)
  testthat::expect_false(result$history_or_response_columns_read)
  testthat::expect_identical(result$network_requests, 0L)
  testthat::expect_identical(readRDS(file.path(x$output, "weather_summary.rds")), summary)
  testthat::expect_true(file.exists(result$lineage$path))
  testthat::expect_error(mws_run(x), "new exclusive")
})

testthat::test_that("changed source bytes cannot be accepted under an old completion identity", {
  x <- mws_fixture(); manifest <- mws_read(x$manifest)
  cat("changed", file = manifest$sources[[1L]]$frozen$path, append = TRUE)
  testthat::expect_error(mws_run(x), "identity changed")
  testthat::expect_false(dir.exists(x$output))
})

testthat::test_that("missing or duplicated endpoints refuse preparation even with rewritten JSON hashes", {
  x <- mws_fixture(function(x) { x$records[[224L]] <- x$records[[223L]]; x })
  testthat::expect_error(mws_run(x), "ordered origin task")
  x <- mws_fixture(function(x) { x$tasks[[224L]] <- x$tasks[[223L]]; x$records[[224L]] <- x$records[[223L]]; x })
  testthat::expect_error(mws_run(x), "distinct role/lead")
  x <- mws_fixture(function(x) { x$daily$date[28] <- x$daily$date[27]; x })
  testthat::expect_error(mws_run(x), "Complete daily calendar")
})

testthat::test_that("wrong depth, member count, issue, fixed point and geometry are rejected", {
  edits <- list(
    function(d) { d$surface$bottom_m <- 1; d },
    function(d) { d$metadata$numberOfForecastsInEnsemble <- 29L; d },
    function(d) { d$issue_date <- "2021-01-21"; d },
    function(d) { d$cell$index <- 76797L; d },
    function(d) { d$metadata$iScansNegatively <- 1L; d },
    function(d) { d$metadata$scaledValueOfSecondFixedSurface <- 2L; d })
  for (edit in edits) {
    x <- mws_fixture(function(x) { x$records[[1L]]$fields[[1L]]$decoded <- edit(x$records[[1L]]$fields[[1L]]$decoded); x })
    testthat::expect_error(mws_run(x))
    testthat::expect_false(dir.exists(x$output))
  }
})

testthat::test_that("daily physical operators and conditional precision semantics are checked", {
  edits <- list(
    function(x) { x$daily$ppt_mm[1] <- x$daily$ppt_mm[1]+.01; x },
    function(x) { x$daily$ppt_conditional_bound_mm[1] <- 0; x },
    function(x) { x$daily$soil_conditional_bound_m3_m3[1] <- -1; x },
    function(x) { x$daily$observed_member_comparison[1] <- "True"; x },
    function(x) { x$flags$source_adopted <- TRUE; x })
  for (edit in edits) {
    x <- mws_fixture(edit); testthat::expect_error(mws_run(x)); testthat::expect_false(dir.exists(x$output))
  }
})

testthat::test_that("archive version and receipt range identity are checked against bound inventory", {
  x <- mws_fixture(function(x) { key <- x$tasks[[1L]]$key; x$objects[[key]]$etag <- '"different-edition"'; x })
  testthat::expect_error(mws_run(x), "archive object differs")
  x <- mws_fixture(function(x) { x$records[[1L]]$fields[[1L]]$range$end <- 999L; x })
  testthat::expect_error(mws_run(x), "receipt request or payload")
})

testthat::test_that("CLI accepts only explicit bound inputs and a new output path", {
  testthat::expect_error(mws_main(character()), "Usage")
  testthat::expect_error(mws_main(c("--manifest", "x", "--completion", "x", "--output-dir", "x", "--repo-root", "x")), "Usage")
})
