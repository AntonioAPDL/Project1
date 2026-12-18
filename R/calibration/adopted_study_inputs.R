# Read-only consumer of the adopted source scope. Numerical preparation remains
# immutable; source acceptance does not grant calibration or fitting permission.
study_input_scope_wrap <- function(preparation, release, release_ref) {
  need <- function(ok, msg) if (!isTRUE(ok)) stop(msg, call. = FALSE)
  blocked <- c("production_fit_ready", "calibration_agreed", "numeric_priors_selected",
    "fitting_authorized", "full_history_fitting_authorized")
  need(identical(release$kind, "adopted_study_input_scope_v1") &&
    identical(release$source_adopted, TRUE) &&
    all(vapply(blocked, function(k) identical(release[[k]], FALSE), TRUE)),
    "Adopted inputs must remain read-only")
  rows <- release$origins
  dates <- vapply(rows, `[[`, "", "origin")
  need(!anyDuplicated(dates) && setequal(dates, preparation$origins) &&
    identical(preparation$fitting_authorized, FALSE), "Preparation catalogue differs")
  eligible <- vapply(rows, function(x) identical(x$primary_input_eligible, TRUE) &&
    identical(x$input_scope_accepted, TRUE), TRUE)
  need(sum(eligible) == release$summary$input_scope_accepted_origins &&
    length(dates) == release$summary$catalogue_origins, "Adopted counts differ")
  names(rows) <- dates
  context <- function(origin) {
    need(is.character(origin) && length(origin) == 1L && !is.na(origin) &&
      origin %in% dates, "Unknown study origin")
    need(origin %in% dates[eligible], "Origin excluded from adopted primary input scope")
    list(kind = "adopted_study_input_context_v1", release = release_ref,
      origin = origin, planned_role = rows[[origin]]$planned_role,
      season = rows[[origin]]$season, source_dispositions = release$source_dispositions,
      source_scope_adopted = TRUE, strict_historical_publication_reconstructed = FALSE,
      production_fit_ready = FALSE, calibration_agreed = FALSE,
      production_fitting_authorized = FALSE)
  }
  view <- function(origin, ...) {
    scope <- context(origin) # Exclusions checked before any arrays are read.
    x <- preparation$view(origin, ...)
    need(identical(x$view$origin, origin) && identical(x$products$origin, origin),
      "Prepared origin differs")
    x$adopted_study_input_context <- scope
    x
  }
  map <- function(input, variant, direct_settings) {
    expected <- context(input$view$origin)
    need(identical(input$adopted_study_input_context, expected) &&
      identical(input$products$origin, expected$origin), "Adopted input context differs")
    m <- preparation$map(input, variant, direct_settings)
    need(identical(m$binding$origin, expected$origin) &&
      identical(m$binding$production_fitting_authorized, FALSE), "Mapped origin or permission differs")
    # Keep all three consumed binding locations consistent. Arrays are untouched.
    m$binding$adopted_study_input_context <- expected
    m$calibration$binding <- m$binding
    m$legacy_frame$shared_input_binding <- m$binding
    m
  }
  list(view = view, map = map, origins = dates[eligible], catalogue = unname(rows),
    release = release, source_scope_adopted = TRUE, fitting_authorized = FALSE,
    production_fit_ready = FALSE)
}

adopted_study_inputs <- function(pointer_path, repo_root = getwd()) {
  need <- function(ok, msg) if (!isTRUE(ok)) stop(msg, call. = FALSE)
  read <- function(path) jsonlite::read_json(path, simplifyVector = FALSE)
  pointer <- read(pointer_path); r <- pointer$release
  need(identical(pointer$kind, "current_adopted_study_input_scope_v1") &&
    identical(pointer$source_adopted, TRUE) &&
    identical(pointer$calibration_agreed, FALSE) &&
    identical(pointer$fitting_authorized, FALSE) && identical(pointer$production_fit_ready, FALSE) &&
    file.exists(r$path) && file.info(r$path)$size == r$bytes &&
    identical(digest::digest(file = r$path, algo = "sha256"), r$sha256),
    "Changed or promoted adopted input pointer")
  # Reuse the approval/proposal/chain validator, rather than creating a second
  # scientific acceptance implementation in R. It reads metadata only.
  script <- file.path(repo_root, "scripts/adopt_study_input_scope.py")
  result <- system2("python3", c("-B", shQuote(script), "--validate-release", shQuote(r$path)),
    stdout = TRUE, stderr = TRUE)
  need(is.null(attr(result, "status")), paste("Adopted release validation failed:", paste(result, collapse = "\n")))
  release <- read(r$path)
  source(file.path(repo_root, "R/calibration/glofas_spatial_input_preparation.R"), local = TRUE)
  prepared <- glofas_spatial_input_preparation(release$bindings$glofas_spatial_handoff$path, repo_root)
  need(identical(prepared$base$policy_sha256, release$bindings$retrospective_history_policy$sha256) &&
    identical(prepared$paired_inputs, read(release$bindings$glofas_selected_arrays$path)),
    "Numerical preparation differs from adopted release")
  study_input_scope_wrap(prepared, release, r)
}
