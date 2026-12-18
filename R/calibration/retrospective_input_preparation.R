# Read-only preparation under the owner's retrospective training-history policy.
# This does not replace either strict source loader or the 2010 diagnostic reader.
retrospective_input_preparation <- function(policy_path, repo_root = getwd()) {
  need <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
  need(requireNamespace("jsonlite", quietly = TRUE) && requireNamespace("digest", quietly = TRUE),
    "jsonlite and digest are required")
  read <- function(path) jsonlite::read_json(path, simplifyVector = FALSE)
  checked <- function(ref) {
    need(is.list(ref) && setequal(names(ref), c("path", "bytes", "sha256")) &&
      is.character(ref$path) && length(ref$path) == 1L && file.exists(ref$path) &&
      !file.info(ref$path)$isdir && identical(Sys.readlink(ref$path), "") &&
      identical(normalizePath(ref$path), ref$path) && file.info(ref$path)$size == ref$bytes &&
      identical(digest::digest(file = ref$path, algo = "sha256"), ref$sha256),
      "Bound retrospective preparation input changed")
    ref$path
  }
  policy <- read(policy_path)
  need(identical(policy$kind, "retrospective_training_history_preparation_policy_v1") &&
    identical(policy$schema_version, 1L) && identical(policy$scope, "INPUT_PREPARATION_ONLY") &&
    identical(policy$recipe, "nldas_prefix_gefs_recent") && identical(policy$history_start, "1993-01-01") &&
    identical(policy$information_cutoff, "T23:59:00Z") && identical(policy$origin_count, 51L),
    "Require the explicit scoped retrospective preparation policy")
  need(all(vapply(c("retrospective_history_assumption_accepted", "existing_gap_fills_preserved",
    "known_revision_masks_preserved", "issued_forecasts_required"), function(k)
      identical(policy[[k]], TRUE), TRUE)) &&
    all(vapply(c("strict_real_time_history_reconstructed", "existing_source_statuses_overwritten",
      "source_adopted", "fit_inputs_ready", "fitting_authorized", "calibration_protocol_agreed",
      "article_changed"), function(k) identical(policy[[k]], FALSE), TRUE)),
    "Preparation cannot grant source, calibration or fitting approval")
  release_path <- checked(policy$input_release)
  release <- read(release_path)
  need(identical(policy$source_view, release$source_evidence_view), "Policy and release source views differ")
  source_view <- read(checked(policy$source_view))
  for (ref in policy$evidence) checked(ref)
  ids <- unlist(source_view$recipes[[policy$recipe]]$required_profile_ids, use.names = FALSE)
  need(length(ids) == 11L && !anyDuplicated(ids) && setequal(ids, names(policy$profiles)),
    "A disposition is required for each of the eleven primary source profiles")
  archive_ids <- c("gauge_utc_history", "nldas_fora_rainf_prefix", "nldas_noah_soil0_10_prefix",
    "nwm_history", "glofas_history")
  for (id in ids) {
    p <- policy$profiles[[id]]; s <- source_view$profiles[[id]]
    need(all(vapply(c("role", "provider_dataset_id", "native_field_id"), function(k)
      identical(p[[k]], s[[k]]), TRUE)) && identical(s$complete_consumed_support, TRUE) &&
      identical(p$historical_publication_reconstructed, FALSE) &&
      identical(p$scientifically_accepted, FALSE) && length(p$remaining_claims) > 0L &&
      identical(p$historical_edition_treatment, if (id %in% archive_ids)
        "DOCUMENTED_RETROSPECTIVE_TRAINING_ARCHIVE" else "RETAIN_ISSUED_FORECAST_EVIDENCE_REQUIREMENT"),
      paste("Source disposition does not match its numerical role:", id))
  }
  need(identical(policy$physical_decisions$glofas_fixed_cell, "PENDING_PREDICTOR_ROLE_DECISION") &&
    identical(policy$physical_decisions$nwm_crosswalk_scope, "PENDING_VERSION_SCOPE_DISPOSITION") &&
    identical(policy$physical_decisions$nldas_gefs_transition,
      "DISTINCT_PROCESSES_NO_AUTOMATIC_RESCALING_OR_EQUIVALENCE"),
    "The historical-edition assumption cannot settle physical representation")
  owner <- new.env(parent = baseenv())
  sys.source(file.path(repo_root, "R/calibration/completed_input_diagnostic.R"), envir = owner)
  # Reuse the existing identity checks and forecast weather decoder, without
  # relaxing the diagnostic reader's own 2010-start restriction.
  diagnostic <- owner$completed_input_diagnostic(release_path, repo_root)
  gauge <- utils::read.csv(checked(release$gauge), stringsAsFactors = FALSE)
  weather <- utils::read.csv(checked(release$weather), stringsAsFactors = FALSE)
  engine <- new.env(parent = baseenv()); engine$tail <- utils::tail
  for (file in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R"))
    sys.source(file.path(repo_root, "R/calibration", file), envir = engine)
  engine$.shared_inputs_v2_directory <- normalizePath(file.path(repo_root, "R/calibration"), mustWork = TRUE)
  cache <- new.env(parent = emptyenv())
  csv <- function(ref) {
    if (!exists(ref$sha256, cache, inherits = FALSE))
      assign(ref$sha256, utils::read.csv(checked(ref), stringsAsFactors = FALSE), cache)
    get(ref$sha256, cache, inherits = FALSE)
  }
  policy_hash <- digest::digest(file = policy_path, algo = "sha256")
  view <- function(origin, recipe = "ppt_soil", antecedent_days = 3L, initial_lag = NULL,
      precip_transform = "log1p", scaling = "zscore", carry_in = NULL,
      feature_preflight = NULL) {
    need(is.character(origin) && length(origin) == 1L && origin %in% diagnostic$origins, "Unknown origin")
    meta <- release$origins[[origin]]
    dates <- as.character(seq(as.Date(policy$history_start), as.Date(origin), by = "day"))
    g <- gauge[match(dates, gauge$date), ]; w <- weather[match(dates, weather$date), ]
    need(identical(g$date, dates) && identical(w$date, dates), "Full daily history is incomplete")
    observed <- g$gauge_observed & dates < origin
    need(!anyNA(observed) && identical(sum(observed), as.integer(meta$gauge_training_observed_days)),
      "Registered gauge mask changed")
    history <- data.frame(date = dates, ppt_mm = w$ppt_mm, soil_m3_m3 = w$soil_m3_m3,
      gauge_cms = ifelse(observed, g$gauge_cms, NA_real_), gauge_observed = observed)
    for (source in c("nwm", "glofas")) {
      input <- csv(meta$hydrological_sources[[source]]$history)
      need(!anyDuplicated(input$date), "Duplicate product history date")
      values <- as.numeric(input$value[match(dates, input$date)])
      need(all(is.finite(values)) && all(values >= 0), "Missing product history support")
      history[[paste0(source, "_cms")]] <- values
      history[[paste0(source, "_observed")]] <- TRUE
    }
    prepared <- engine$shared_inputs_prepare_mean_v3(history, diagnostic$weather_summary(origin), origin,
      recipe = recipe, history_start = policy$history_start, diagnostic_start = NULL,
      antecedent_days = antecedent_days, initial_lag = initial_lag,
      precip_transform = precip_transform, scaling = scaling, carry_in = carry_in,
      feature_preflight = feature_preflight)
    prepared$retrospective_preparation_policy <- list(policy_id = policy$policy_id,
      sha256 = policy_hash, historical_edition_assumption = TRUE,
      strict_real_time_history_reconstructed = FALSE, physical_decisions = policy$physical_decisions)
    products <- engine$shared_inputs_attach_products_v2(prepared,
      csv(meta$hydrological_sources$nwm$forecast), csv(meta$hydrological_sources$glofas$forecast))
    list(view = prepared, products = products, source_release = release,
      scientific_sources_accepted = FALSE, fitting_authorized = FALSE)
  }
  map <- function(input, variant, direct_settings) {
    need(identical(input$view$retrospective_preparation_policy$sha256, policy_hash) &&
      identical(input$view$effective_history_start, policy$history_start) &&
      identical(input$scientific_sources_accepted, FALSE) && identical(input$fitting_authorized, FALSE),
      "The model mapping requires this explicit retrospective preparation policy")
    mapped <- diagnostic$map(input, variant, direct_settings)
    mapped$binding$retrospective_preparation_policy <- input$view$retrospective_preparation_policy
    mapped
  }
  list(view = view, map = map, origins = diagnostic$origins, release = release,
    policy = policy, policy_sha256 = policy_hash, fitting_authorized = FALSE)
}
