#!/usr/bin/env Rscript
# Preparation-only comparison of deterministic GEFS weather predictors.
# No data acquisition, response columns, fitting, or scientific tuning.

wmf_require <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
wmf_identity <- function(path) {
  wmf_require(file.exists(path), paste("Missing input", path))
  list(path = normalizePath(path), bytes = unname(file.info(path)$size),
    sha256 = digest::digest(file = path, algo = "sha256"))
}
wmf_check_identity <- function(identity) {
  wmf_require(is.list(identity) && is.character(identity$path) && length(identity$path) == 1L &&
    is.character(identity$sha256) && length(identity$sha256) == 1L &&
    grepl("^[0-9a-f]{64}$", identity$sha256), "A bound source identity is required")
  actual <- wmf_identity(identity$path)
  wmf_require(identical(actual$sha256, identity$sha256) &&
    (is.null(identity$bytes) || actual$bytes == identity$bytes), "Source identity changed")
  actual
}
wmf_load_builder <- function(repo_root) {
  path <- file.path(repo_root, "R", "calibration", "input_contract.R")
  owner <- new.env(parent = baseenv())
  sys.source(path, envir = owner)
  list(build = owner$calibration_build_features, identity = wmf_identity(path))
}
wmf_dates <- function(value, label) {
  value <- as.character(value)
  dates <- suppressWarnings(as.Date(value))
  wmf_require(length(value) > 0L && !anyNA(dates) &&
    identical(as.character(dates), value) && !anyDuplicated(value) &&
    !is.unsorted(dates, strictly = TRUE), paste("Invalid or duplicate", label))
  dates
}
wmf_physical <- function(frame, label) {
  wmf_require(is.data.frame(frame) && all(c("date", "ppt_mm", "soil_m3_m3") %in% names(frame)),
    paste("Missing physical columns in", label))
  wmf_dates(frame$date, paste(label, "dates"))
  wmf_require(all(vapply(frame[c("ppt_mm", "soil_m3_m3")], function(x)
    is.numeric(x) && all(is.finite(x)) && all(x >= 0), logical(1))) &&
    all(frame$soil_m3_m3 <= 1), paste("Invalid physical values in", label))
  invisible(frame)
}

# Skipped columns are never parsed as response/product values. The whole-file
# digest binds lineage; only weather and calendar columns enter this audit.
wmf_read_weather_history <- function(path, origin, diagnostic_start = "2010-01-01") {
  header <- names(utils::read.csv(path, nrows = 0L, check.names = FALSE))
  wanted <- c("date", "ppt_mm", "soil_m3_m3")
  wmf_require(all(wanted %in% header), "History omits weather columns")
  classes <- stats::setNames(rep("NULL", length(header)), header)
  classes[wanted] <- c("character", "numeric", "numeric")
  frame <- utils::read.csv(path, colClasses = classes, check.names = FALSE)
  dates <- as.Date(frame$date)
  wmf_require(diagnostic_start >= "2010-01-01", "Real diagnostics cannot start before 2010")
  keep <- dates >= as.Date(diagnostic_start) & dates <= as.Date(origin)
  frame <- frame[keep, wanted, drop = FALSE]
  rownames(frame) <- NULL
  wmf_physical(frame, "diagnostic history")
  wmf_require(identical(frame$date, as.character(seq(as.Date(diagnostic_start), as.Date(origin), by = "day"))),
    "Diagnostic weather history is incomplete")
  frame
}

wmf_read_candidate <- function(path) {
  document <- jsonlite::read_json(path, simplifyVector = FALSE)
  rows <- document$daily_comparisons
  wmf_require(is.list(rows) && length(rows) > 0L, "Candidate has no daily comparisons")
  wmf_require(identical(document$status, "strict_conditional_pass"), "Candidate upstream qualification is not a strict conditional pass")
  wmf_require(all(vapply(rows, function(row) row$variable %in% c("APCP", "SOILW"), logical(1))),
    "Unsupported daily variable")
  dates <- sort(unique(vapply(rows, function(row) row$target_day, "")))
  output <- data.frame(date = dates, ppt_mm = NA_real_, soil_m3_m3 = NA_real_,
    ppt_bound = NA_real_, soil_bound = NA_real_)
  references <- output[, c("date", "ppt_mm", "soil_m3_m3")]
  for (day in dates) for (variable in c("APCP", "SOILW")) {
    selected <- Filter(function(row) identical(row$target_day, day) && identical(row$variable, variable), rows)
    wmf_require(length(selected) == 1L, "Missing or duplicated daily variable")
    row <- selected[[1L]]
    wmf_require(isTRUE(row$all_endpoints_strict_pass) && isTRUE(row$daily_strict_pass) &&
      isTRUE(row$strict_qualified_conditionally), "An upstream strict comparison failed")
    values <- c(row$candidate_mean31, row$cached_mean31, row$strict_absolute_bound31)
    wmf_require(length(values) == 3L && all(is.finite(values)) && all(values >= 0),
      "Invalid daily values or strict bound")
    value_column <- if (variable == "APCP") "ppt_mm" else "soil_m3_m3"
    bound_column <- if (variable == "APCP") "ppt_bound" else "soil_bound"
    index <- match(day, dates)
    output[index, value_column] <- row$candidate_mean31
    output[index, bound_column] <- row$strict_absolute_bound31
    references[index, value_column] <- row$cached_mean31
  }
  wmf_physical(output, "candidate days")
  list(values = output, references = references, source_status = document$status,
    upstream_kind = document$kind)
}

# This allowance concerns local binary64 verification only. It is reported
# separately and never converts a strict scientific bound failure into a pass.
wmf_roundoff <- function(a, b, operation_bound) {
  u <- .Machine$double.eps / 2
  n <- as.numeric(operation_bound)
  wmf_require(is.finite(n) && n >= 1 && n * u < 1, "Invalid arithmetic operation bound")
  (n * u / (1 - n * u)) * pmax(1, abs(a), abs(b))
}
wmf_log_bound <- function(reference, bound) {
  wmf_require(all(is.finite(reference)) && all(reference >= 0) &&
    all(is.finite(bound)) && all(bound >= 0), "Invalid nonnegative transform interval")
  lower <- pmax(0, reference - bound)
  # Stable differences of log1p endpoints, with no added offset or dry cutoff.
  pmax(log1p((reference - lower) / (1 + lower)), log1p(bound / (1 + reference)))
}
wmf_transform <- function(x, transformation) {
  wmf_require(transformation %in% c("identity", "log1p"), "Unsupported precipitation transform")
  if (transformation == "identity") x else log1p(x)
}
wmf_feature_check <- function(reference, candidate, bound, operation_bound) {
  difference <- candidate - reference
  local_allowance <- wmf_roundoff(reference, candidate, operation_bound)
  inside <- abs(difference) <= bound
  borderline <- !inside & (abs(difference) - bound <= local_allowance)
  list(difference = difference, absolute_difference = abs(difference), strict_bound = bound,
    within_strict_bound = inside, local_binary64_check_allowance = local_allowance,
    numerical_borderline_hold = borderline,
    status = ifelse(inside, "conditional_bound_pass",
      ifelse(borderline, "numerical_borderline_hold", "strict_bound_failure")))
}

# Independent scalar calendar implementation: no production lag/scaling helper.
wmf_independent_design <- function(history, forecast, recipe, antecedent_days,
    transformation, scaling, initial_lag = "zero_before_start") {
  wmf_require(initial_lag == "zero_before_start", "This diagnostic declares zero_before_start explicitly")
  physical <- rbind(history[, c("date", "ppt_mm", "soil_m3_m3")], forecast[, c("date", "ppt_mm", "soil_m3_m3")])
  # ISO dates are exact integral day counts. Convert once so scalar match()
  # remains independent of production's outer() construction without repeatedly
  # formatting an entire Date vector for every row and lag.
  dates <- as.numeric(as.Date(physical$date))
  feature <- cbind(PPT = wmf_transform(physical$ppt_mm, transformation), SOIL = physical$soil_m3_m3)
  if (recipe != "ppt_soil") {
    antecedent <- numeric(nrow(physical))
    for (i in seq_len(nrow(physical))) {
      before <- numeric(antecedent_days)
      for (lag in seq_len(antecedent_days)) {
        position <- match(dates[i] - lag, dates)
        if (is.na(position)) {
          wmf_require(dates[i] - lag < dates[1L], "Unavailable internal antecedent date")
          before[lag] <- 0
        } else before[lag] <- physical$ppt_mm[position]
      }
      antecedent[i] <- wmf_transform(sum(before) / antecedent_days, transformation)
    }
    feature <- cbind(feature, antecedent)
    colnames(feature)[ncol(feature)] <- paste0("PPT_antecedent", antecedent_days)
  }
  if (recipe == "ppt_soil_antecedent_interaction")
    feature <- cbind(feature, PPT_x_SOIL = feature[, "PPT"] * feature[, "SOIL"])
  h <- seq_len(nrow(history)); f <- nrow(history) + seq_len(nrow(forecast))
  center <- if (scaling == "zscore") colMeans(feature[h, , drop = FALSE]) else rep(0, ncol(feature))
  spread <- rep(1, ncol(feature))
  if (scaling != "none") for (j in seq_len(ncol(feature))) {
    values <- feature[h, j]
    average <- sum(values) / length(values)
    spread[j] <- sqrt(sum((values - average)^2) / (length(values) - 1L))
  }
  constant <- !is.finite(spread) | spread <= 1e-12
  spread[constant] <- 1
  names(center) <- names(spread) <- colnames(feature)
  scaled <- sweep(sweep(feature, 2L, center, "-"), 2L, spread, "/")
  list(raw_history = feature[h, , drop = FALSE], raw_future = feature[f, , drop = FALSE],
    X_history = scaled[h, , drop = FALSE], X_future = scaled[f, , drop = FALSE],
    center = center, spread = spread, constant_features = names(spread)[constant])
}

wmf_pointwise <- function(reference, candidate) {
  output <- list(); cursor <- 0L
  selected <- match(candidate$date, reference$date)
  wmf_require(!anyNA(selected), "Candidate day lies outside the reference calendar")
  ref <- reference[selected, , drop = FALSE]
  for (transformation in c("identity", "log1p")) {
    p <- wmf_transform(ref$ppt_mm, transformation)
    cp <- wmf_transform(candidate$ppt_mm, transformation)
    bp <- if (transformation == "identity") candidate$ppt_bound else wmf_log_bound(ref$ppt_mm, candidate$ppt_bound)
    values <- list(PPT = list(ref = p, cand = cp, bound = bp),
      SOIL = list(ref = ref$soil_m3_m3, cand = candidate$soil_m3_m3, bound = candidate$soil_bound),
      PPT_x_SOIL = list(ref = p * ref$soil_m3_m3, cand = cp * candidate$soil_m3_m3,
        bound = abs(ref$soil_m3_m3) * bp + abs(p) * candidate$soil_bound + bp * candidate$soil_bound))
    for (feature in names(values)) {
      z <- values[[feature]]; check <- wmf_feature_check(z$ref, z$cand, z$bound, 32L)
      cursor <- cursor + 1L
      output[[cursor]] <- data.frame(date = candidate$date, transform = transformation, feature = feature,
        reference = z$ref, candidate = z$cand, as.data.frame(check), stringsAsFactors = FALSE)
    }
  }
  do.call(rbind, output)
}

wmf_raw_future_bounds <- function(history, reference, bounds, recipe, antecedent_days, transformation) {
  p <- wmf_transform(reference$ppt_mm, transformation)
  bp <- if (transformation == "identity") bounds$ppt_bound else wmf_log_bound(reference$ppt_mm, bounds$ppt_bound)
  out <- cbind(PPT = bp, SOIL = bounds$soil_bound)
  if (recipe != "ppt_soil") {
    dates <- c(history$date, reference$date)
    values <- c(history$ppt_mm, reference$ppt_mm)
    uncertainty <- c(rep(0, nrow(history)), bounds$ppt_bound)
    antecedent_bound <- numeric(nrow(reference))
    for (i in seq_len(nrow(reference))) {
      preceding <- as.character(as.Date(reference$date[i]) - seq_len(antecedent_days))
      position <- match(preceding, dates)
      wmf_require(!anyNA(position), "Forecast antecedent boundary is unavailable")
      value <- sum(values[position]) / antecedent_days
      bound <- sum(uncertainty[position]) / antecedent_days
      antecedent_bound[i] <- if (transformation == "identity") bound else wmf_log_bound(value, bound)
    }
    out <- cbind(out, antecedent_bound)
    colnames(out)[ncol(out)] <- paste0("PPT_antecedent", antecedent_days)
  }
  if (recipe == "ppt_soil_antecedent_interaction") out <- cbind(out,
    PPT_x_SOIL = abs(reference$soil_m3_m3) * bp + abs(p) * bounds$soil_bound + bp * bounds$soil_bound)
  out
}

wmf_compare_complete <- function(history, reference, candidate, builder, antecedent_days = 3L) {
  wmf_require(identical(candidate$date, reference$date), "A complete candidate calendar is required; sparse filling is prohibited")
  origin <- as.character(max(as.Date(history$date)))
  specs <- expand.grid(recipe = c("ppt_soil", "ppt_soil_antecedent", "ppt_soil_antecedent_interaction"),
    transformation = c("identity", "log1p"), scaling = c("none", "sd", "zscore"), stringsAsFactors = FALSE)
  reports <- vector("list", nrow(specs)); rows <- list(); cursor <- 0L
  for (i in seq_len(nrow(specs))) {
    spec <- specs[i, ]
    args <- list(history = history, origin = origin, recipe = spec$recipe,
      antecedent_days = antecedent_days, scaling = spec$scaling,
      initial_lag = "zero_before_start", precip_transform = spec$transformation,
      history_start = history$date[1L], horizon = nrow(reference))
    ref <- do.call(builder, c(args, list(forecast = reference)))
    cand <- do.call(builder, c(args, list(forecast = candidate[, c("date", "ppt_mm", "soil_m3_m3")])))
    independent <- wmf_independent_design(history, reference, spec$recipe, antecedent_days,
      spec$transformation, spec$scaling)
    independent_candidate <- wmf_independent_design(history, candidate, spec$recipe, antecedent_days,
      spec$transformation, spec$scaling)
    operations <- 16 * (nrow(history) + nrow(reference) + antecedent_days + ncol(ref$X_future)) + 64
    independent_pass <- TRUE; max_reference_difference <- 0
    for (pair in list(list(ref$X_history, independent$X_history), list(ref$X_future, independent$X_future),
      list(cand$X_history, independent_candidate$X_history), list(cand$X_future, independent_candidate$X_future))) {
      difference <- abs(pair[[1L]] - pair[[2L]])
      independent_pass <- independent_pass && all(difference <= wmf_roundoff(pair[[1L]], pair[[2L]], operations))
      max_reference_difference <- max(max_reference_difference, difference)
    }
    wmf_require(independent_pass, "Production feature construction disagrees with independent arithmetic")
    wmf_require(identical(ref$X_history, cand$X_history) &&
      identical(ref$feature_spec$center, cand$feature_spec$center) &&
      identical(ref$feature_spec$spread, cand$feature_spec$spread), "Future values changed historical scaling")
    raw_bound <- wmf_raw_future_bounds(history, reference, candidate, spec$recipe, antecedent_days, spec$transformation)
    bound <- sweep(raw_bound, 2L, ref$feature_spec$spread, "/")
    for (j in seq_len(ncol(ref$X_future))) {
      check <- wmf_feature_check(ref$X_future[, j], cand$X_future[, j], bound[, j], operations)
      cursor <- cursor + 1L
      rows[[cursor]] <- data.frame(date = reference$date, recipe = spec$recipe,
        transform = spec$transformation, scaling = spec$scaling, feature = colnames(ref$X_future)[j],
        reference = ref$X_future[, j], candidate = cand$X_future[, j], as.data.frame(check), stringsAsFactors = FALSE)
    }
    reports[[i]] <- list(recipe = spec$recipe, transform = spec$transformation, scaling = spec$scaling,
      independent_builder_pass = independent_pass, independent_max_difference = max_reference_difference,
      independent_arithmetic_operation_bound = operations,
      future_mutation_leaves_scaling_identical = TRUE, center = as.list(ref$feature_spec$center),
      spread = as.list(ref$feature_spec$spread), constant_features = ref$feature_spec$constant_features,
      initial_lag = "zero_before_start", normalization_authoritative = FALSE)
  }
  list(specifications = reports, comparisons = do.call(rbind, rows))
}

wmf_audit <- function(reference, candidate, history = NULL, builder = NULL, antecedent_days = 3L) {
  wmf_physical(reference, "reference forecast"); wmf_physical(candidate, "candidate forecast")
  wmf_require(all(c("ppt_bound", "soil_bound") %in% names(candidate)) &&
    all(is.finite(candidate$ppt_bound)) && all(candidate$ppt_bound >= 0) &&
    all(is.finite(candidate$soil_bound)) && all(candidate$soil_bound >= 0), "Candidate strict physical bounds are required")
  wmf_require(nrow(reference) == 28L && identical(reference$date,
    as.character(seq(as.Date(reference$date[1L]), by = "day", length.out = 28L))), "Reference requires a complete 28-day calendar")
  pointwise <- wmf_pointwise(reference, candidate)
  complete <- identical(reference$date, candidate$date)
  production <- NULL
  reference_verification <- NULL
  if (complete && !is.null(history)) {
    wmf_require(is.function(builder), "The actual production builder is required")
    production <- wmf_compare_complete(history, reference, candidate, builder, antecedent_days)
    reference_verification <- production$specifications
  } else if (!is.null(history)) {
    wmf_require(is.function(builder), "The actual production builder is required")
    reference_only <- reference
    reference_only$ppt_bound <- reference_only$soil_bound <- 0
    # This is explicitly a complete REFERENCE self-check, never a candidate
    # path completed with reference values. No candidate antecedent is assessed.
    reference_verification <- wmf_compare_complete(history, reference, reference_only,
      builder, antecedent_days)$specifications
  }
  assessed <- c(pointwise$within_strict_bound,
    if (!is.null(production)) production$comparisons$within_strict_bound else logical())
  list(kind = "weather_mean_predictor_sensitivity", status = if (all(assessed))
      "assessed_predictors_conditionally_compatible" else "strict_predictor_hold",
    candidate_days = nrow(candidate), reference_days = nrow(reference),
    complete_candidate_calendar = complete, sparse_candidate_filled = FALSE,
    real_complete_production_design_assessed = !is.null(production),
    complete_reference_builder_verification = reference_verification,
    antecedents = if (!is.null(production)) "assessed_with_explicit_common_diagnostic_history" else "NOT_ASSESSED",
    pointwise = pointwise, complete_design = production,
    historical_scaling = list(source_qualified = FALSE, authoritative = FALSE,
      effective_start = if (!is.null(history)) history$date[1L] else NULL,
      effective_end = if (!is.null(history)) tail(history$date, 1L) else NULL,
      purpose = "diagnostic_weather_only_2010_prefix", final_scaled_acceptance = "PENDING_ELIGIBLE_HISTORY"),
    practical_equivalence = "UNDECIDED_NO_INDEPENDENT_EFFECT_BUDGET",
    predictive_equivalence_assessed = FALSE, source_adopted = FALSE,
    fit_inputs_ready = FALSE, model_fits_started = 0L,
    response_columns_parsed = FALSE, verification_read = FALSE,
    assumptions = c("Upstream strict GRIB/arithmetic bounds remain conditional",
      "Binary64 verification allowance is separate and never rescues a strict bound failure",
      "Shared history is unchanged; changed rolling-history scaling requires a separate assessment",
      "Zero-before-start is an explicit diagnostic boundary convention, not a claim about unobserved 2009 weather"))
}

wmf_main <- function(args = commandArgs(trailingOnly = TRUE)) {
  wmf_require(length(args) == 4L && identical(args[c(1L, 3L)], c("--spec", "--output")),
    "Usage: Rscript audit_weather_mean_features.R --spec SPEC.json --output NEW.json")
  wmf_require(!file.exists(args[4L]), "Output already exists; immutable reports are never overwritten")
  spec_identity <- wmf_identity(args[2L])
  spec <- jsonlite::read_json(args[2L], simplifyVector = FALSE)
  wmf_require(identical(spec$kind, "weather_mean_feature_audit_spec") &&
    identical(spec$diagnostic_start, "2010-01-01"), "An explicit 2010 diagnostic specification is required")
  inputs <- lapply(spec$inputs, wmf_check_identity)
  wmf_require(all(c("reference", "candidate_analysis") %in% names(inputs)), "Reference and candidate bindings required")
  reference <- utils::read.csv(inputs$reference$path, colClasses = c(date = "character"), check.names = FALSE)
  reference <- reference[, c("date", "ppt_mm", "soil_m3_m3")]
  wmf_require(identical(reference$date, as.character(as.Date(spec$origin) + 1:28)),
    "Reference calendar differs from the declared origin")
  candidate <- wmf_read_candidate(inputs$candidate_analysis$path)
  matching <- match(candidate$references$date, reference$date)
  wmf_require(!anyNA(matching), "Candidate comparison day is outside reference")
  # The upstream point table export can differ by binary64 summation roundoff.
  # This verifies reference linkage only, not the candidate strict tolerance.
  for (column in c("ppt_mm", "soil_m3_m3")) wmf_require(all(
    abs(candidate$references[[column]] - reference[[column]][matching]) <=
      wmf_roundoff(candidate$references[[column]], reference[[column]][matching], 256)),
    "Candidate references do not reproduce the bound reference table")
  history <- if (!is.null(inputs$history)) wmf_read_weather_history(inputs$history$path,
    spec$origin, spec$diagnostic_start) else NULL
  builder <- wmf_load_builder(spec$repo_root)
  wmf_require(!is.null(spec$builder) && identical(builder$identity$sha256, spec$builder$sha256), "Production builder changed")
  result <- wmf_audit(reference, candidate$values, history, builder$build)
  result$specification <- spec_identity; result$inputs <- inputs; result$builder <- builder$identity
  result$environment <- list(R = R.version.string, platform = R.version$platform,
    jsonlite = as.character(utils::packageVersion("jsonlite")))
  dir.create(dirname(args[4L]), recursive = TRUE, showWarnings = FALSE)
  jsonlite::write_json(result, args[4L], auto_unbox = TRUE, pretty = TRUE, digits = 17, null = "null", na = "null")
  cat(result$status, "; candidate days:", result$candidate_days,
    "; complete production design:", result$real_complete_production_design_assessed,
    "; model fits: 0\n")
  invisible(result)
}

if (sys.nframe() == 0L) wmf_main()
