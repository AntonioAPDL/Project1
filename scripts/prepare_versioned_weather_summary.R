#!/usr/bin/env Rscript
# Versioned producer lineage and the unchanged qualified physical validation.
vws_require <- function(ok, reason) if (!isTRUE(ok)) stop(reason, call. = FALSE)
vws_oracle <- function(repo_root) {
  path <- file.path(repo_root, "scripts/prepare_mean_weather_summary.R")
  vws_require(identical(digest::digest(file = path, algo = "sha256"),
    "60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb"),
    "Qualified numerical oracle changed")
  e <- new.env(parent = baseenv()); sys.source(path, envir = e); e
}
vws_schema <- function(x) if (is.null(x$schema_version)) 1L else x$schema_version
vws_prefix <- function(ref, e) {
  actual <- e$mws_identity(ref$path)
  vws_require(actual$bytes >= ref$bytes && ref$bytes >= 0 && ref$bytes <= .Machine$integer.max,
    "Ledger prefix length invalid")
  connection <- file(ref$path, "rb"); on.exit(close(connection))
  raw <- readBin(connection, "raw", n = as.integer(ref$bytes))
  vws_require(length(raw) == ref$bytes && identical(digest::digest(raw, algo = "sha256", serialize = FALSE), ref$sha256),
    "Ledger prefix changed")
  invisible(ref)
}
vws_profile <- function(manifest, completion, qualification) {
  any(vapply(qualification$supported_schemas, function(p) identical(p$manifest_kind, manifest$kind) &&
    p$manifest_schema_version == vws_schema(manifest) && identical(p$completion_kind, completion$kind) &&
    p$completion_schema_version == vws_schema(completion) &&
    identical(p$producer_sha256, completion$producer_source$sha256), TRUE))
}
vws_validate_lineage <- function(completion_path, manifest_path, qualification_path, oracle) {
  e <- oracle; id <- e$mws_identity; check <- e$mws_checked; read <- e$mws_read; same <- e$mws_same_identity
  completion_id <- id(completion_path); manifest_id <- id(manifest_path); qualification_id <- id(qualification_path)
  completion <- read(completion_path); manifest <- read(manifest_path); q <- read(qualification_path)
  vws_require(identical(q$kind, "gefs_weather_producer_qualification") && q$schema_version == 1 &&
    identical(q$status, "qualified") && identical(q$root_review_approved, TRUE) &&
    identical(q$numerical_engine_sha256, "60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb"),
    "Trusted versioned producer qualification required")
  check(q$root_manifest)
  vws_require(vws_profile(manifest, completion, q), "Unsupported producer schema")
  vws_require(identical(completion$kind, "gefs_future_mean_origin_candidate") &&
    identical(completion$status, "complete") && same(completion$manifest, manifest_id) &&
    completion$mean_control_parents == 224 && completion$native_fields == 448 && completion$daily_rows == 28,
    "Complete identity-bound origin required")
  e$mws_false(completion); e$mws_false(manifest)
  vws_require(identical(completion$source_eligibility, "UNRESOLVED") &&
    identical(completion$first_publication_proven, FALSE) && identical(manifest$first_publication_proven, FALSE) &&
    manifest$historical_requests == 0, "Source and fitting readiness cannot be inferred")
  for (ref in q$producer_sources) check(ref)
  check(completion$producer_source)
  same_bits <- function(a,b) is.list(a) && is.list(b) && identical(a$sha256,b$sha256) && isTRUE(a$bytes==b$bytes)
  vws_require(any(vapply(q$producer_sources, same_bits, TRUE, completion$producer_source)),
    "Actual producer is not qualified")
  for (pair in manifest$sources) { check(pair$original); check(pair$frozen) }
  vws_require(any(vapply(manifest$sources, function(pair) same(pair$frozen, completion$producer_source) &&
    any(vapply(q$producer_sources,function(qualified) same_bits(qualified,completion$producer_source) &&
      (same(qualified,pair$original) || same(qualified,pair$frozen)),TRUE)), TRUE)),
    "Actual producer outside qualified original-to-frozen execution closure")
  root_id <- q$root_manifest; root <- read(root_id$path)
  vws_require(identical(root$kind, "gefs_future_mean_candidate_campaign") && vws_schema(root) == 1,
    "Original root campaign required")
  compare_recipe <- function(m) {
    e$mws_false(m)
    profiles <- Filter(function(p) identical(p$manifest_kind, m$kind) && p$manifest_schema_version == vws_schema(m), q$supported_schemas)
    vws_require(length(profiles) > 0L && any(vapply(m$sources, function(pair)
      any(vapply(profiles, function(p) identical(pair$frozen$sha256, p$producer_sha256), TRUE)), TRUE)),
      "Ancestor execution source is not qualified for its schema")
    vws_require(same(m$catalogue, root$catalogue) && identical(m$tasks, root$tasks) &&
      all(vapply(c("source_body_bytes", "index_body_bytes", "maximum_total_attempts", "maximum_attempts_per_request", "workers"),
        function(k) !is.null(m$limits[[k]]) && identical(m$limits[[k]], root$limits[[k]]), TRUE)),
      "Scientific calendar/catalogue/lifetime recipe changed")
  }
  compare_recipe(manifest)
  nodes <- list()
  if (identical(manifest$kind, "gefs_future_mean_candidate_campaign")) {
    vws_require(same(manifest_id, root_id), "Unrecognized original campaign")
  } else if (vws_schema(manifest) == 1) {
    vws_require(identical(manifest$kind, "gefs_future_mean_continuation_campaign"), "Unsupported continuation kind")
    nodes <- list(list(manifest = manifest$ancestor_manifest, receipt = manifest$ancestor_receipt, ledger = manifest$inherited_ledger))
    vws_require(same(completion$recovery_ancestor, manifest$ancestor_receipt), "Legacy recovery ancestor differs")
  } else if (vws_schema(manifest) == 2) {
    vws_require(identical(manifest$kind, "gefs_future_mean_continuation_campaign") &&
      same(manifest$root_manifest, root_id) && same(completion$root_manifest, root_id) &&
      same(completion$parent_receipt, manifest$parent_receipt) &&
      same(completion$producer_qualification, qualification_id), "Versioned producer/parent qualification differs")
    nodes <- manifest$ancestry
    vws_require(is.list(nodes) && length(nodes) >= 2L &&
      same(nodes[[length(nodes)]]$manifest, manifest$parent_manifest) &&
      same(nodes[[length(nodes)]]$receipt, manifest$parent_receipt) &&
      same(nodes[[length(nodes)]]$ledger, manifest$parent_ledger), "Immediate parent chain differs")
  } else stop("Unsupported producer schema", call. = FALSE)
  seen <- character(); previous <- NULL
  for (i in seq_along(nodes)) {
    node <- nodes[[i]]; for (key in c("manifest", "receipt", "ledger")) check(node[[key]])
    vws_require(!node$manifest$sha256 %in% seen && !same(node$manifest, manifest_id), "Cyclic or duplicated ancestor")
    seen <- c(seen, node$manifest$sha256)
    m <- read(node$manifest$path); r <- read(node$receipt$path)
    vws_require((identical(m$kind, "gefs_future_mean_candidate_campaign") && vws_schema(m) == 1) ||
      (identical(m$kind, "gefs_future_mean_continuation_campaign") && vws_schema(m) %in% c(1,2)), "Unknown ancestor schema")
    compare_recipe(m); e$mws_false(r)
    known_receipt <- if (vws_schema(m) == 2) identical(r$kind, "gefs_future_mean_generation_receipt") &&
      identical(r$closed, TRUE) && r$status %in% c("complete", "phase_complete", "checkpoint", "finished_with_holds", "deferred_service") else
      r$kind %in% c("gefs_future_mean_campaign_receipt", "gefs_future_mean_continuation_receipt_v1") &&
        r$status %in% c("failed", "deferred", "checkpoint", "complete")
    vws_require(isTRUE(known_receipt) && same(r$manifest, node$manifest) && same(r$ledger, node$ledger),
      "Unsettled or mismatched ancestor receipt")
    if (i == 1L) vws_require(same(node$manifest, root_id), "Chain does not begin at original root")
    if (!is.null(previous)) {
      parent_manifest <- if (vws_schema(m) == 1) m$ancestor_manifest else m$parent_manifest
      parent_receipt <- if (vws_schema(m) == 1) m$ancestor_receipt else m$parent_receipt
      parent_ledger <- if (vws_schema(m) == 1) m$inherited_ledger else m$parent_ledger
      vws_require(same(parent_manifest, previous$manifest) && same(parent_receipt, previous$receipt) &&
        same(parent_ledger, previous$ledger), "Ancestry skips or alters immediate parent")
      vws_prefix(list(path = node$ledger$path, bytes = previous$ledger$bytes, sha256 = previous$ledger$sha256), e)
      if (vws_schema(m) == 2) vws_require(identical(m$ancestry, nodes[seq_len(i-1L)]) &&
        same(m$root_manifest, root_id) && identical(r$pending_requests, 0L) && identical(r$active_reservations, 0L),
        "Nested ancestor chain or settled state differs")
    }
    for (pair in m$sources) { check(pair$original); check(pair$frozen) }
    previous <- node
  }
  check(manifest$catalogue); check(completion$daily_means); check(completion$native_provenance)
  list(kind = "versioned_gefs_actual_producer_lineage", schema_version = 1L, root_manifest = root_id,
    manifest = manifest_id, producer_source = completion$producer_source, ancestry = nodes,
    qualification = qualification_id, numerical_oracle = qualification_oracle_identity)
}

# Static original numerical/calendar/native checks; no run-time AST rewriting.
vws_numeric_engine <- function(completion_path, manifest_path, output_dir, repo_root) {
  completion_id <- mws_identity(completion_path); manifest_id <- mws_identity(manifest_path)
  completion <- mws_read(completion_path); manifest <- mws_read(manifest_path)
  converter_original <- mws_identity(file.path(repo_root, "scripts/prepare_versioned_weather_summary.R"))
  invoked <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
  converter_id <- if (length(invoked) == 1L && basename(invoked) == "prepare_versioned_weather_summary.R") mws_identity(invoked) else converter_original
  mws_require(identical(converter_id$sha256, converter_original$sha256), "Executed converter differs from bound repository source")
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
  receipt$numerical_expression_parity <- vws_numerical_parity
  receipt$producer_qualification <- vws_qualification_identity
  receipt$schema_lineage <- vws_verified_lineage
  receipt$numerical_validator_engine <- vws_oracle_identity
  lineage <- receipt[c("producer_qualification", "schema_lineage", "numerical_validator_engine", "numerical_expression_parity",
    "completion", "manifest", "producer_source", "daily_means", "native_provenance",
    "catalogue", "validator", "converter", "converter_repository_source", "fixed_point", "weather_summary")]
  jsonlite::write_json(lineage, file.path(output_dir, "lineage.json"), auto_unbox = TRUE,
    pretty = TRUE, digits = 17)
  receipt$lineage <- mws_identity(file.path(output_dir, "lineage.json"))
  jsonlite::write_json(receipt, file.path(output_dir, "validation_receipt.json"), auto_unbox = TRUE,
    pretty = TRUE, digits = 17, null = "null")
  for (path in list.files(output_dir, full.names = TRUE)) Sys.chmod(path, mode = "0444")
  receipt
}

vws_assert_numerical_parity <- function(oracle) {
  span <- function(f) {
    expressions <- as.list(body(f))
    assignment <- function(x,name) is.call(x) && identical(x[[1L]],as.name("<-")) && identical(x[[2L]],as.name(name))
    begin <- which(vapply(expressions,assignment,TRUE,"origin"))
    end <- which(vapply(expressions,assignment,TRUE,"receipt"))
    vws_require(length(begin)==1L && length(end)==1L && end>begin,"Numerical parity boundary changed")
    lapply(expressions[seq.int(begin,end)],function(x) paste(deparse(x,width.cutoff=500L),collapse="\n"))
  }
  reference <- span(oracle$prepare_mean_weather_summary); actual <- span(vws_numeric_engine)
  vws_require(identical(reference,actual),"Qualified numerical validation expressions changed")
  list(kind="static_original_numerical_expression_parity",expressions=length(actual),
    sha256=digest::digest(actual,algo="sha256",serializeVersion=2L))
}

prepare_versioned_weather_summary <- function(completion_path, manifest_path, qualification_path, output_dir, repo_root) {
  oracle <- vws_oracle(repo_root)
  numerical_parity <- vws_assert_numerical_parity(oracle)
  qualification_oracle_identity <- oracle$mws_identity(file.path(repo_root, "scripts/prepare_mean_weather_summary.R"))
  # Keep the chain validator explicit and independent from numerical expressions.
  validator <- vws_validate_lineage
  context <- new.env(parent = environment(validator)); context$qualification_oracle_identity <- qualification_oracle_identity
  environment(validator) <- context
  lineage <- validator(completion_path, manifest_path, qualification_path, oracle)
  numeric <- vws_numeric_engine; context <- new.env(parent = oracle)
  context$vws_qualification_identity <- oracle$mws_identity(qualification_path)
  context$vws_verified_lineage <- lineage; context$vws_oracle_identity <- qualification_oracle_identity
  context$vws_numerical_parity <- numerical_parity
  environment(numeric) <- context
  out <- numeric(completion_path, manifest_path, output_dir, repo_root)
  for (key in c("root_manifest", "manifest", "producer_source", "qualification", "numerical_oracle")) oracle$mws_checked(lineage[[key]])
  out
}
vws_main <- function(args = commandArgs(trailingOnly = TRUE)) {
  vws_require(length(args) == 10L && identical(args[c(1,3,5,7,9)],
    c("--completion", "--manifest", "--qualification", "--output-dir", "--repo-root")),
    "Usage: --completion FILE --manifest FILE --qualification FILE --output-dir NEW --repo-root REPOSITORY")
  x <- prepare_versioned_weather_summary(args[2], args[4], args[6], args[8], args[10])
  cat(x$status, "; versioned actual producer; rows:28; native references:448; fits:0\n")
  invisible(x)
}
if (sys.nframe() == 0L) vws_main()
