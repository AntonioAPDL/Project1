# Shared pre-launch restrictions for bounded optimization witnesses only.
# No model, package installation, network request or output write occurs here.

amo_models <- function() {
  as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
}

amo_fail <- function(message) stop(paste0("[AMO_SCOPE] ", message), call. = FALSE)

amo_resolve_path <- function(path, must_exist = TRUE) {
  if (!is.character(path) || length(path) != 1L || is.na(path) || !nzchar(path)) amo_fail("One nonempty path is required")
  path <- path.expand(path)
  if (any(strsplit(path, "[/\\\\]")[[1L]] == "..")) amo_fail("Parent traversal is not permitted")
  if (file.exists(path) || dir.exists(path)) return(normalizePath(path, mustWork = TRUE))
  if (must_exist) amo_fail(paste("Missing path:", path))
  suffix <- character(); ancestor <- path
  while (!file.exists(ancestor) && !dir.exists(ancestor)) {
    suffix <- c(basename(ancestor), suffix)
    parent <- dirname(ancestor)
    if (identical(parent, ancestor)) amo_fail("Cannot resolve the output ancestor")
    ancestor <- parent
  }
  do.call(file.path, as.list(c(normalizePath(ancestor, mustWork = TRUE), suffix)))
}

amo_inside <- function(path, root) identical(path, root) || startsWith(path, paste0(root, "/"))

amo_protected_roots <- function(repo_root = getwd(), protected_roots = character()) {
  repo <- amo_resolve_path(repo_root)
  roots <- c(repo, protected_roots)
  pointer <- file.path(repo, "config", "he2_current_authority.json")
  if (file.exists(pointer)) {
    data <- jsonlite::read_json(pointer, simplifyVector = TRUE)
    for (key in c("article_root", "campaign_root")) if (!is.null(data[[key]]) && nzchar(data[[key]])) roots <- c(roots, data[[key]])
    manifest <- data$publication_manifest
    if (!is.null(manifest) && nzchar(manifest)) {
      if (!file.exists(manifest)) amo_fail("The authority publication manifest is missing")
      tab <- utils::read.csv(manifest, stringsAsFactors = FALSE, check.names = FALSE)
      for (key in intersect(c("run_root", "artifact_run_root"), names(tab))) {
        for (path in unique(tab[[key]][!is.na(tab[[key]]) & nzchar(tab[[key]])])) {
          roots <- c(roots, if (basename(dirname(path)) == "runs") dirname(dirname(path)) else path)
        }
      }
    }
  }
  unique(vapply(roots, amo_resolve_path, character(1L), must_exist = FALSE))
}

amo_guard_output <- function(output_dir, repo_root = getwd(), protected_roots = character()) {
  out <- amo_resolve_path(output_dir, must_exist = FALSE)
  link <- Sys.readlink(output_dir)
  if (file.exists(out) || dir.exists(out) || (!is.na(link) && nzchar(link))) amo_fail("Output must be a new path")
  roots <- amo_protected_roots(repo_root, protected_roots)
  if (any(vapply(roots, function(root) amo_inside(out, root), logical(1L)))) amo_fail("Output is inside a protected source/article/reference root")
  list(output_dir = out, protected_roots = roots)
}

amo_csv <- function(path, fields, dates, expected, tolerance = 2e-12) {
  x <- utils::read.csv(path, stringsAsFactors = FALSE, check.names = FALSE)
  if (!identical(names(x), fields) || nrow(x) != length(dates)) amo_fail(paste("Synthetic schema/row count differs:", basename(path)))
  parsed <- suppressWarnings(as.Date(x[[1L]]))
  if (anyNA(parsed) || !identical(as.character(parsed), as.character(dates))) amo_fail(paste("Synthetic daily dates differ:", basename(path)))
  actual <- as.matrix(x[-1L]); suppressWarnings(storage.mode(actual) <- "double")
  expected <- as.matrix(expected)
  if (!identical(dim(actual), dim(expected)) || any(!is.finite(actual)) ||
      any(abs(actual - expected) > tolerance * (1 + abs(expected)))) amo_fail(paste("Consumed values do not match the deterministic recipe:", basename(path)))
  invisible(TRUE)
}

amo_verify_recipe <- function(paths, spec, n, start, cutoff) {
  horizons <- as.integer(spec$forecast_horizons); members <- as.integer(spec$members)
  if (length(horizons) != 2L || anyNA(horizons) || !(1L < horizons[2L] && horizons[2L] < horizons[1L] && horizons[1L] <= 28L) ||
      !identical(as.numeric(horizons), as.numeric(spec$forecast_horizons)) ||
      !identical(members, c(3L, 2L)) || !identical(as.numeric(members), as.numeric(spec$members)) ||
      !identical(as.numeric(spec$seed), 20261206) ||
      !identical(spec$scale, "log1p_cms")) amo_fail("Unknown synthetic recipe, horizons, members, seed or scale")
  h <- horizons[1L]; k <- horizons[2L]; t <- seq_len(n) - 1L; tf <- seq_len(h) - 1L
  dates <- seq(start, by = "day", length.out = n + h)
  if (dates[n] != cutoff) amo_fail("History start/count/cutoff are inconsistent")
  flow <- function(z) 1.8 + .13 * sin(z / 6) + .04 * cos(z / 3) + .002 * z
  cov <- function(z) cbind(2 + .25 * sin(z / 5), .4 + .05 * cos(z / 7), .2 * sin(z / 9) + z * .002)
  for (name in names(paths)) {
    path <- paths[[name]]
    if (name == "retros.csv") amo_csv(path, c("Date", "USGS", "GloFAS", "NWS3.0"), dates[seq_len(n)],
      cbind(flow(t), flow(t) + .08 + .02 * sin(t), flow(t) - .04 + .03 * cos(t)))
    else if (name == "usgs.csv") amo_csv(path, c("Date", "discharge_cms"), dates[seq_len(n)], expm1(flow(t)))
    else if (name == "glofas.csv") amo_csv(path, c("target_date", "member1", "member2", "member3"), dates[n + seq_len(h)],
      cbind(flow(n + tf) + .07 + .01 * tf, flow(n + tf) - .03 + .005 * tf, flow(n + tf) + .02))
    else if (name == "nws.csv") amo_csv(path, c("target_date", "member1", "member2"), dates[n + seq_len(k)],
      cbind(flow(n + seq_len(k) - 1L) + .04, flow(n + seq_len(k) - 1L) - .06))
    else if (name == "features.csv") {
      z <- seq_len(n + h) - 1L; v <- cov(z)
      fields <- c("date", "PPT", "SOIL", "PCA", paste0("PPT_lag", 1:3), paste0("SOIL_lag", 1:3), "PPT_sq", "SOIL_sq", "PPT_x_SOIL")
      lagp <- vapply(1:3, function(lag) cov(z - lag)[, 1L], numeric(length(z)))
      lags <- vapply(1:3, function(lag) cov(z - lag)[, 2L], numeric(length(z)))
      amo_csv(path, fields, dates, cbind(v, lagp, lags, v[, 1L]^2, v[, 2L]^2, v[, 1L] * v[, 2L]))
    } else if (name %in% c("ppt.csv", "soil.csv", "pca.csv", "eli.csv", "oni.csv")) {
      j <- switch(name, "ppt.csv" = 1L, "soil.csv" = 2L, 3L)
      first <- if (name %in% c("pca.csv", "eli.csv", "oni.csv")) "time" else "Date"
      ds <- dates
      if (name == "eli.csv") {
        parts <- as.POSIXlt(ds); parts$year <- parts$year + 170L; ds <- as.Date(parts)
      }
      amo_csv(path, c(first, "value"), ds, cov(seq_len(n + h) - 1L)[, j])
    } else if (name == "parameters.txt") {
      expected <- c("site_code=11160500", sprintf("start_forecast='%s'", cutoff + 1L), "percentiles=c(.15,.85)",
        sprintf("KK=%d", h), "k_syy=100", "harmonics=c(1,2,1/6.8333333)", "v_vs=100", "sig.init=1", "gam.init=0",
        "tol=.0015", "n.IS=64", "n.samp=64", sprintf("k_step_ahead=%d", h), "dqlm.ind=FALSE", "fix.sigma=FALSE", "fix.gamma=FALSE")
      if (!identical(readLines(path, warn = FALSE), expected)) amo_fail("Parameter assignments differ from the verified synthetic recipe")
    } else amo_fail(paste("Unknown consumed fixture file:", name))
  }
  list(recipe = "quantile_audit_fixture_v1", forecast_horizons = horizons, members = members,
       feature_columns = if ("features.csv" %in% names(paths)) names(utils::read.csv(paths[["features.csv"]], nrows = 0L))[-1L] else character())
}

amo_guard_inputs <- function(manifest_path, consumed_paths, history_rows, history_start, cutoff_date,
                             output_dir, model, protected_roots = character(), warm_start = FALSE,
                             offline = TRUE, scope = "synthetic", repo_root = getwd()) {
  if (!requireNamespace("jsonlite", quietly = TRUE) || !requireNamespace("digest", quietly = TRUE)) amo_fail("jsonlite and digest are required")
  if (length(model) != 1L || !model %in% amo_models()) amo_fail("Unregistered model; require one of the nine canonical variants")
  if (!identical(scope, "synthetic") || !identical(warm_start, FALSE) || !identical(offline, TRUE)) amo_fail("Only offline synthetic inputs with fresh initialization are admitted")
  if (!is.numeric(history_rows) || length(history_rows) != 1L || !is.finite(history_rows) || history_rows != floor(history_rows) || history_rows < 2 || history_rows > 512) amo_fail("Synthetic history must contain an integer 2..512 rows")
  n <- as.integer(history_rows); start <- as.Date(history_start); cutoff <- as.Date(cutoff_date)
  if (length(start) != 1L || length(cutoff) != 1L || anyNA(c(start, cutoff))) amo_fail("Explicit valid history bounds are required")
  manifest_path <- amo_resolve_path(manifest_path); fixture <- dirname(manifest_path)
  spec <- jsonlite::read_json(manifest_path, simplifyVector = TRUE)
  if (!identical(spec$kind, "deterministic_synthetic") || !identical(as.numeric(spec$history_rows), as.numeric(n)) ||
      !identical(as.character(spec$origin), as.character(cutoff))) amo_fail("Manifest kind/history/origin differs from actual input bounds")
  hashes <- unlist(spec$files, use.names = TRUE)
  if (!length(hashes) || is.null(names(hashes)) || anyDuplicated(names(hashes)) ||
      any(!grepl("^[A-Za-z0-9_.-]+$", names(hashes))) || any(!grepl("^[a-f0-9]{64}$", hashes))) amo_fail("Malformed fixture file/hash register")
  all_paths <- stats::setNames(file.path(fixture, names(hashes)), names(hashes))
  for (name in names(all_paths)) {
    path <- amo_resolve_path(all_paths[[name]])
    if (!amo_inside(path, fixture) || !identical(digest::digest(file = path, algo = "sha256"), hashes[[name]])) amo_fail(paste("Fixture bytes changed or escape fixture root:", name))
  }
  required <- if (startsWith(model, "N-")) c("retros.csv", "nws.csv", "glofas.csv", "features.csv") else
    c("parameters.txt", "retros.csv", "usgs.csv", "nws.csv", "glofas.csv", "ppt.csv", "soil.csv", "pca.csv", "eli.csv", "oni.csv", "features.csv")
  if (!is.character(consumed_paths) || is.null(names(consumed_paths)) || anyDuplicated(names(consumed_paths)) ||
      !setequal(names(consumed_paths), required) || !all(required %in% names(hashes))) amo_fail("The complete actual consumed-file mapping is required for this model")
  for (name in names(consumed_paths)) if (!identical(amo_resolve_path(consumed_paths[[name]]), amo_resolve_path(all_paths[[name]]))) amo_fail(paste("Actual consumed path is not the verified fixture:", name))
  layout <- amo_verify_recipe(consumed_paths, spec, n, start, cutoff)
  output <- amo_guard_output(output_dir, repo_root, c(fixture, protected_roots))
  list(status = "pass", scope = "bounded_deterministic_synthetic", model = model,
       manifest_path = manifest_path, manifest_sha256 = digest::digest(file = manifest_path, algo = "sha256"),
       consumed_paths = as.list(consumed_paths), consumed_sha256 = as.list(hashes[names(consumed_paths)]),
       all_fixture_sha256 = as.list(hashes), history_rows = n, history_start = as.character(start),
       cutoff_date = as.character(cutoff), layout = layout, output_dir = output$output_dir,
       protected_roots = output$protected_roots, warm_start = FALSE, offline = TRUE,
       full_data_execution_permitted = FALSE)
}
