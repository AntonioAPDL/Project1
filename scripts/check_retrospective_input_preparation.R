#!/usr/bin/env Rscript
# Read-only 1993-start witnesses; no model driver is sourced or called.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 3L) stop("Usage: check_retrospective_input_preparation.R REPO POLICY NEW_RECEIPT")
repo <- normalizePath(args[[1L]], mustWork = TRUE)
policy_path <- normalizePath(args[[2L]], mustWork = TRUE)
out <- args[[3L]]
if (file.exists(out) || !dir.exists(dirname(out))) stop("Require a fresh receipt path")
source(file.path(repo, "R/calibration/retrospective_input_preparation.R"))
need <- function(ok, text) if (!isTRUE(ok)) stop(text, call. = FALSE)
owner <- retrospective_input_preparation(policy_path, repo)
policy <- owner$policy
refused <- function(expr) inherits(tryCatch(force(expr), error = identity), "error")
temp <- tempfile("changed-policy-", tmpdir = dirname(out), fileext = ".json")
negative <- function(change) {
  changed <- change(policy)
  jsonlite::write_json(changed, temp, auto_unbox = TRUE, null = "null", digits = NA)
  result <- refused(retrospective_input_preparation(temp, repo))
  unlink(temp)
  need(result, "Unsafe policy mutation was accepted")
}
negative(function(p) { p$fitting_authorized <- TRUE; p })
negative(function(p) { p$strict_real_time_history_reconstructed <- TRUE; p })
negative(function(p) { p$profiles$gefs_future_ppt$historical_edition_treatment <-
  "DOCUMENTED_RETROSPECTIVE_TRAINING_ARCHIVE"; p })
negative(function(p) { p$profiles$gauge_utc_history <- NULL; p })
negative(function(p) { p$input_release$sha256 <- strrep("0", 64); p })
negative(function(p) { p$physical_decisions$glofas_fixed_cell <- "QUALIFIED"; p })
need(refused(owner$view("not-an-origin")), "Unknown origin was accepted")
source(file.path(repo, "R/calibration/completed_input_diagnostic.R"))
old <- completed_input_diagnostic(policy$input_release$path, repo)
need(refused(old$view(owner$origins[[1L]], diagnostic_start = "1993-01-01")),
  "The existing diagnostic boundary changed")

# One witness for each registered NWM/GloFAS operational-version combination.
# Old 918 model maps and native readbacks are reused, not rerun.
versions <- vapply(owner$release$origins, function(m) paste(
  m$hydrological_sources$nwm$declared_operational_version,
  m$hydrological_sources$glofas$declared_operational_version, sep = "/"), "")
origins <- names(versions)[!duplicated(versions)]
gauge <- read.csv(owner$release$gauge$path, stringsAsFactors = FALSE)
weather <- read.csv(owner$release$weather$path, stringsAsFactors = FALSE)
records <- list(); maps <- list()
cases <- c(lapply(origins, function(o) list(origin = o, recipe = "ppt_soil")),
  lapply(c(owner$origins[[1L]], tail(owner$origins, 1L)), function(o)
    list(origin = o, recipe = "ppt_soil_antecedent_interaction")))
for (case in cases) {
  started <- proc.time()[["elapsed"]]
  x <- owner$view(case$origin, recipe = case$recipe,
    initial_lag = if (case$recipe == "ppt_soil") NULL else "zero_before_start")
  v <- x$view
  dates <- as.character(seq(as.Date("1993-01-01"), as.Date(case$origin), by = "day"))
  g <- gauge[match(dates, gauge$date), ]; w <- weather[match(dates, weather$date), ]
  mask <- g$gauge_observed & dates < case$origin
  need(identical(v$calendar$state_dates, dates) && !v$diagnostic_view && !v$synthetic_fixture &&
    identical(v$effective_history_start, "1993-01-01") && !v$fit_inputs_ready && !v$fitting_authorized &&
    identical(v$physical$history$ppt_mm, w$ppt_mm) &&
    identical(v$physical$history$soil_m3_m3, w$soil_m3_m3) &&
    identical(unname(v$observations$observed[, "gauge"]), mask) &&
    isTRUE(all.equal(unname(v$observations$log1p_cms[, "gauge"]),
      ifelse(mask, log1p(g$gauge_cms), NA_real_), tolerance = 0)) &&
    !tail(mask, 1L) && identical(v$retrospective_preparation_policy$sha256, owner$policy_sha256),
    "1993 calendar, physical values, masks, transformation or permission changed")
  need(all(is.finite(c(v$features$X_history, v$features$X_future))) &&
    nrow(v$features$X_history) == length(dates) && nrow(v$features$X_future) == 28L &&
    identical(v$features$feature_spec$scaling_fit_start, "1993-01-01") &&
    identical(v$features$feature_spec$scaling_fit_end, case$origin) &&
    max(abs(colMeans(v$features$X_history))) < 1e-12,
    "Full-history feature preparation differs")
  records[[length(records)+1L]] <- list(origin = case$origin, recipe = case$recipe,
    operational_versions = versions[[case$origin]], state_days = length(dates),
    gauge_observed_days = sum(mask), gauge_missing_days = sum(!mask),
    first_state = dates[[1L]], last_gauge_target = tail(dates[mask], 1L),
    feature_columns = colnames(v$features$X_history),
    feature_sha256 = v$features$feature_identity_sha256,
    initial_lag = if (case$recipe == "ppt_soil") NULL else "zero_before_start",
    elapsed_seconds = proc.time()[["elapsed"]]-started)
  if (case$origin == owner$origins[[1L]]) {
    direct <- list(enabled = TRUE, feature_names = colnames(v$features$X_history),
      prior_variance = 1, discount = 1-1e-10)
    if (case$recipe == "ppt_soil") {
      changed <- x; changed$view$retrospective_preparation_policy$sha256 <- strrep("0", 64)
      need(refused(owner$map(changed, "N-M-T1", direct)), "Unbound history policy was mapped")
    }
    for (variant in c("N-M-T1", "AL-M-T0", "exAL-U-T1")) {
      mapped <- owner$map(x, variant, direct)
      need(!mapped$binding$production_fitting_authorized &&
        !mapped$binding$historical_availability_qualified &&
        identical(mapped$binding$retrospective_preparation_policy$sha256, owner$policy_sha256) &&
        identical(mapped$X, v$features$X_history) && nrow(mapped$X) == length(dates) &&
        is.na(tail(mapped$y, 1L)) && all(is.na(mapped$forecast$nws_members[9:28, ])),
        "1993 mapping or no-fit boundary changed")
      maps[[length(maps)+1L]] <- list(origin = case$origin, recipe = case$recipe,
        variant = variant, feature_sha256 = mapped$binding$feature_identity_sha256,
        retrospective_policy_sha256 = mapped$binding$retrospective_preparation_policy$sha256)
    }
  }
}
reference <- function(path) list(path = normalizePath(path, mustWork = TRUE), bytes = file.info(path)$size,
  sha256 = digest::digest(file = path, algo = "sha256"))
report <- list(kind = "retrospective_input_preparation_check_v1", schema_version = 1L,
  status = "PASS_READ_ONLY_1993_PREPARATION", created_utc = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"),
  policy = reference(policy_path), input_release = policy$input_release,
  code = lapply(file.path(repo, c("R/calibration/retrospective_input_preparation.R",
    "scripts/check_retrospective_input_preparation.R")), reference),
  registered_origins = length(owner$origins), distinct_version_combinations = length(origins),
  actual_full_history_views = length(records), actual_mappings = length(maps),
  negative_checks = 9L, views = records, mappings = maps,
  sources_scientifically_accepted = FALSE, fitting_authorized = FALSE, model_fits_started = 0L,
  calibration_selected = FALSE, article_changed = FALSE, network_requests = 0L,
  settings_are_layout_only = TRUE, retained_data_arrays = FALSE,
  R_version = R.version.string, package_versions = list(jsonlite = as.character(packageVersion("jsonlite")),
    digest = as.character(packageVersion("digest"))))
jsonlite::write_json(report, out, auto_unbox = TRUE, pretty = TRUE, null = "null", digits = NA)
cat(report$status, "views", length(records), "maps", length(maps), "no fits\n")
