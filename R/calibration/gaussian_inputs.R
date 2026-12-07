# Opt-in Gaussian adapters for the strict issued-input contract. No model fit,
# observation variance update, verification read or legacy materializer here.

calibration_gaussian_read_spec <- function(path, expected_sha256 = NULL) {
  actual <- calibration_input_sha256(path)
  if (!is.null(expected_sha256) && nzchar(expected_sha256) && !identical(actual, expected_sha256))
    calibration_input_error("Calibration specification hash mismatch")
  spec <- calibration_input_json(path)
  required <- c("schema_version", "manifest_path", "expected_manifest_sha256", "origin", "recipe", "policy")
  if (!all(required %in% names(spec)) || !identical(as.integer(spec$schema_version), 1L) ||
      !is.character(spec$expected_manifest_sha256) || length(spec$expected_manifest_sha256) != 1L ||
      !grepl("^[0-9a-f]{64}$", spec$expected_manifest_sha256))
    calibration_input_error("Incomplete pinned calibration input specification")
  if (!is.null(spec$internal_scale) && !identical(spec$internal_scale, "log1p_cms"))
    calibration_input_error("Gaussian calibration inputs require log1p_cms")
  list(spec = spec, identity = list(path = normalizePath(path), sha256 = actual))
}

calibration_gaussian_member_matrix <- function(identity, origin, source) {
  identity <- calibration_input_read_identity(identity)
  frame <- utils::read.csv(identity$path, stringsAsFactors = FALSE, check.names = FALSE)
  if (!source %in% c("nws", "glofas")) calibration_input_error("Unknown discharge source")
  count <- if (source == "nws") 7L else 51L
  first <- if (source == "nws") 1L else 0L
  horizon <- if (source == "nws") 8L else 28L
  columns <- sprintf("member_%02d", first + seq_len(count) - 1L)
  calibration_input_required(frame, c("target_date", columns), paste(source, "issued forecast"))
  if (!setequal(grep("^member_", names(frame), value = TRUE), columns) || nrow(frame) != horizon ||
      !calibration_input_same_dates(calibration_input_date(as.character(frame$target_date), "discharge target dates"),
        seq(as.Date(origin) + 1, by = "day", length.out = horizon)))
    calibration_input_error("Discharge member dimensions or target dates differ")
  if (any(!vapply(frame[columns], is.numeric, logical(1)))) calibration_input_error("Discharge members must be numeric")
  raw <- as.matrix(frame[, columns, drop = FALSE])
  if (any(!is.finite(raw)) || any(raw < 0)) calibration_input_error("Invalid physical discharge forecast")
  list(members = log1p(raw), identity = identity, horizon = horizon,
    transform = "log1p_each_member_then_arithmetic_mean")
}

calibration_discharge_availability <- function(policy, origin) {
  pending <- character(); checked <- list()
  if (!identical(policy$release$status, "declared"))
    return(list(pending = c("nwm_release_pending", "glofas_release_pending"), checked = checked))
  time <- function(value) {
    if (!is.character(value) || length(value) != 1L || !grepl("Z$", value)) calibration_input_error("Product availability must use an explicit UTC timestamp")
    out <- as.POSIXct(value, format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
    if (is.na(out)) calibration_input_error("Invalid product availability time")
    out
  }
  decision <- time(policy$release$decision_time_utc)
  for (source in c("nwm", "glofas")) {
    evidence <- policy$release$products[[source]]
    if (is.null(evidence) || !identical(evidence$status, "declared")) {
      pending <- c(pending, paste0(source, "_release_pending")); next
    }
    if (!is.character(evidence$evidence) || length(evidence$evidence) != 1L || !nzchar(evidence$evidence))
      calibration_input_error("Each consumed discharge product requires release evidence")
    available <- time(evidence$available_utc)
    issue <- time(paste0(as.character(origin), if (source == "nwm") "T12:00:00Z" else "T00:00:00Z"))
    if (available < issue || available > decision)
      calibration_input_error("Consumed ", source, " forecast is unavailable at the declared decision")
    checked[[source]] <- c(evidence, list(known_issue_utc = format(issue, "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")))
  }
  list(pending = pending, checked = checked)
}

calibration_issued_load_inputs <- function(spec_path, variant, horizon_cap = 28L,
    expected_spec_sha256 = NULL) {
  route <- calibration_variant_parts(variant)
  if (length(horizon_cap) != 1L || !is.finite(horizon_cap) || horizon_cap < 3 || horizon_cap != as.integer(horizon_cap))
    calibration_input_error("Invalid Gaussian horizon cap")
  selected <- calibration_gaussian_read_spec(spec_path, expected_spec_sha256)
  spec <- selected$spec
  if (!is.null(spec$variant) && !identical(spec$variant, variant)) calibration_input_error("Specification/active variant mismatch")
  cutoff <- Sys.getenv("UNIFIED_CUTOFF_DATE", "")
  if (nzchar(cutoff) && !identical(cutoff, spec$origin)) calibration_input_error("Specification/active cutoff mismatch")
  value <- function(key, default) if (is.null(spec[[key]])) default else spec[[key]]
  carry <- NULL
  if (!is.null(spec$carry_in_file)) {
    carry_id <- calibration_input_read_identity(spec$carry_in_file)
    carry <- utils::read.csv(carry_id$path, stringsAsFactors = FALSE)
  }
  prepared <- calibration_prepare_inputs(spec$manifest_path, spec$origin, spec$recipe,
    policy = spec$policy, expected_manifest_sha256 = spec$expected_manifest_sha256,
    antecedent_days = value("antecedent_days", 3L), scaling = value("scaling", "zscore"),
    initial_lag = value("initial_lag", NULL), carry_in = carry,
    precip_transform = value("precip_transform", "identity"))
  availability <- calibration_discharge_availability(spec$policy, as.Date(spec$origin))
  prepared$readiness$pending <- unique(c(prepared$readiness$pending, availability$pending))
  prepared$readiness$fit_inputs_ready <- isTRUE(prepared$readiness$fit_inputs_ready) && !length(availability$pending)
  prepared$readiness$consumed_discharge_availability <- availability$checked
  if (!isTRUE(prepared$readiness$fit_inputs_ready))
    calibration_input_error("Calibration model loader refuses pending input readiness: ", paste(prepared$readiness$pending, collapse = ","))
  history <- prepared$history
  calibration_input_required(history, c("usgs_cms", "nws_cms", "glofas_cms"), "physical discharge history")
  for (key in c("usgs_cms", "nws_cms", "glofas_cms")) {
    x <- history[[key]]
    if (!is.numeric(x) || any(!is.finite(x)) || any(x < 0)) calibration_input_error("Invalid historical physical discharge: ", key)
    stored <- paste0(key, "_log1p")
    if (stored %in% names(history) && (any(!is.finite(history[[stored]])) ||
        max(abs(history[[stored]] - log1p(x))) > 1e-12)) calibration_input_error("Historical log1p storage mismatch")
  }
  resolved <- calibration_resolve_input_manifest(spec$manifest_path, spec$origin, spec$expected_manifest_sha256)
  refs <- resolved$manifest$forecast_and_verification_inputs
  nws <- calibration_gaussian_member_matrix(refs[["inputs/nws_members.csv"]], spec$origin, "nws")
  glofas <- calibration_gaussian_member_matrix(refs[["inputs/glofas_members.csv"]], spec$origin, "glofas")
  K <- as.integer(min(horizon_cap, 28L)); overlap <- as.integer(min(K, 8L))
  nws_padded <- matrix(NA_real_, K, 7L, dimnames = list(NULL, colnames(nws$members)))
  nws_padded[seq_len(overlap), ] <- nws$members[seq_len(overlap), , drop = FALSE]
  glofas_members <- glofas$members[seq_len(K), , drop = FALSE]
  forecast <- list(nws = as.numeric(rowMeans(nws$members[seq_len(overlap), , drop = FALSE])),
    glofas = as.numeric(rowMeans(glofas_members)), nws_members = nws_padded,
    glofas_members = glofas_members, K = K, K_overlap = overlap, K_max = K,
    K_vec = c(nws = overlap, glofas = K), K_cap = as.integer(horizon_cap),
    nws_len = overlap, glofas_len = K, nws_len_raw = 8L, glofas_len_raw = 28L,
    forecast_dates = as.Date(spec$origin) + seq_len(K))
  calibration <- list(schema_version = 1L, variant = variant, input_specification = selected$identity,
    source_identities = c(prepared$source_identities, list(nws = nws$identity, glofas = glofas$identity)),
    feature_spec = prepared$feature_spec, source_contract = prepared$source_contract,
    readiness = prepared$readiness, fitting_authorized = FALSE, internal_scale = "log1p_cms",
    discharge_mean_order = nws$transform, absent_nwm_after_day8 = "structurally_unavailable_NA_not_imputation")
  if (!is.null(spec$carry_in_file)) calibration$source_identities$carry_in <- carry_id
  calibration_input_read_identity(selected$identity)
  invisible(lapply(calibration$source_identities, calibration_input_read_identity))
  common <- list(y = log1p(history$usgs_cms), dates_hist = as.Date(history$date),
    cutoff_date = as.Date(spec$origin), forecast_start_date = as.Date(spec$origin) + 1,
    forecast_dates = forecast$forecast_dates, X_future = prepared$X_future[seq_len(K), , drop = FALSE],
    forecast = forecast, calibration = calibration,
    input_paths = list(retros = prepared$source_identities$history$path, nws = nws$identity$path,
      glofas = glofas$identity$path, calibration_specification = selected$identity$path))
  if (route$multivariate) {
    common$retros <- list(usgs = common$y, nws = log1p(history$nws_cms), glofas = log1p(history$glofas_cms))
    common$X <- prepared$X_history; common$T <- nrow(history)
  } else common$X_hist <- prepared$X_history
  # An explicitly enabled extension uses the same prepared/scaled features.
  # Its declaration must agree with the active run settings; no environment
  # mutation or numerical parameter selection occurs in this input adapter.
  direct_declared <- spec$direct_regression
  direct_active <- tolower(trimws(Sys.getenv("DIRECT_REGRESSION_ENABLED", "false")))
  if (!is.null(direct_declared) || direct_active != "false") {
    direct_owner <- new.env(parent = baseenv())
    roots <- unique(c(Sys.getenv("CALIBRATION_CODE_ROOT", getwd()), getwd(),
      dirname(getwd()), dirname(dirname(getwd()))))
    paths <- file.path(roots, "R", "calibration", "direct_regression.R")
    paths <- paths[file.exists(paths)]
    if (!length(paths)) calibration_input_error("Cannot locate direct-regression input adapter")
    sys.source(paths[[1L]], envir = direct_owner)
    common <- direct_owner$calibration_direct_apply_inputs(common, direct_declared, variant)
  }
  common
}

calibration_gaussian_load_inputs <- function(spec_path, variant, horizon_cap = 28L,
    expected_spec_sha256 = NULL) {
  if (calibration_variant_parts(variant)$family != "N") calibration_input_error("Gaussian input adapter requires an N variant")
  calibration_issued_load_inputs(spec_path, variant, horizon_cap, expected_spec_sha256)
}

calibration_gaussian_load_opt_in <- function(spec_path, variant, horizon_cap) {
  root <- Sys.getenv("CALIBRATION_CODE_ROOT", getwd())
  isolated <- new.env(parent = baseenv())
  sys.source(file.path(root, "R", "calibration", "input_contract.R"), envir = isolated)
  sys.source(file.path(root, "R", "calibration", "gaussian_inputs.R"), envir = isolated)
  hash <- Sys.getenv("CALIBRATION_INPUT_SPEC_SHA256", "")
  isolated$calibration_gaussian_load_inputs(spec_path, variant, horizon_cap,
    expected_spec_sha256 = if (nzchar(hash)) hash else NULL)
}
