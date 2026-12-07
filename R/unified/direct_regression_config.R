# Explicit orchestration controls for the opt-in direct/transfer specification.
# No numerical values are selected here; callers must supply them in the config.
unified_direct_regression_config <- function(cfg, repo_root = getwd()) {
  owner <- new.env(parent = baseenv())
  sys.source(file.path(repo_root, "R/unified/covariate_state_spec.R"), owner)
  declared <- cfg$models$direct_regression
  if (is.null(declared)) declared <- list(enabled = FALSE)
  if (!is.list(declared)) stop("models.direct_regression must be a list", call. = FALSE)
  if (is.null(declared$enabled)) declared$enabled <- FALSE
  if (isTRUE(declared$enabled)) {
    missing <- setdiff(c("feature_names", "prior_variance", "discount"), names(declared))
    if (length(missing)) stop(sprintf("Explicit models.direct_regression settings required: %s", paste(missing, collapse = ", ")), call. = FALSE)
  }
  settings <- owner$covariate_direct_settings(list(direct_regression = declared))
  env <- c(DIRECT_REGRESSION_ENABLED = if (settings$enabled) "true" else "false")
  if (settings$enabled) {
    rule <- declared$univariate_quantile_forecast_rule
    if (is.null(rule)) rule <- ""
    if (isTRUE(cfg$models$run_exdqlm_univar) && !identical(rule, "historical_discount")) stop("Direct U quantile models require explicit univariate_quantile_forecast_rule='historical_discount'", call. = FALSE)
    if (nzchar(rule) && !identical(rule, "historical_discount")) stop("Unsupported direct univariate quantile forecast rule", call. = FALSE)
    settings$univariate_quantile_forecast_rule <- rule
    env <- c(env, DIRECT_REGRESSION_FEATURES = paste(settings$feature_names, collapse = ","),
      DIRECT_REGRESSION_PRIOR_VARIANCE = format(settings$prior_variance, digits = 17, scientific = TRUE),
      DIRECT_REGRESSION_DISCOUNT = format(settings$discount, digits = 17, scientific = TRUE),
      DIRECT_REGRESSION_U_FORECAST_RULE = rule)
    if (isTRUE(cfg$fit$warm_start$enabled)) stop("Direct regression requires a fresh fit; warm-start specification matching is not qualified", call. = FALSE)
  }
  # The saved run config, rather than an inherited shell setting, selects the model.
  for (nm in names(env)) {
    ambient <- Sys.getenv(nm, "")
    if (!nzchar(ambient)) next
    compatible <- if (nm == "DIRECT_REGRESSION_ENABLED") {
      tolower(trimws(ambient)) %in% if (settings$enabled) c("true", "1") else c("false", "0")
    } else if (nm %in% c("DIRECT_REGRESSION_PRIOR_VARIANCE", "DIRECT_REGRESSION_DISCOUNT")) {
      val <- suppressWarnings(as.numeric(ambient)); is.finite(val) && identical(val, as.numeric(env[[nm]]))
    } else identical(trimws(ambient), env[[nm]])
    if (!compatible) stop(sprintf("Ambient %s conflicts with models.direct_regression", nm), call. = FALSE)
  }
  env <- c(env, CALIBRATION_CODE_ROOT = normalizePath(repo_root, mustWork = TRUE))
  list(enabled = settings$enabled, settings = settings, environment = env,
       filename_suffix = if (settings$enabled) "_direct_v1" else "")
}

unified_direct_result_path <- function(path, direct) {
  if (!isTRUE(direct$enabled)) return(path)
  out <- vapply(path, function(p) {
    regex_end <- "\\.RData$"
    if (endsWith(p, paste0(direct$filename_suffix, regex_end)) || endsWith(p, paste0(direct$filename_suffix, ".RData"))) return(p)
    if (endsWith(p, regex_end)) return(paste0(substr(p, 1L, nchar(p) - nchar(regex_end)), direct$filename_suffix, regex_end))
    if (endsWith(p, ".RData")) return(paste0(substr(p, 1L, nchar(p) - 6L), direct$filename_suffix, ".RData"))
    stop("Direct result path must end in .RData or its anchored regex", call. = FALSE)
  }, character(1), USE.NAMES = FALSE)
  names(out) <- names(path)
  out
}

unified_direct_environment <- function(environment, direct) {
  environment <- environment[!names(environment) %in% names(direct$environment)]
  c(environment, direct$environment)
}

# Freeze the code consumed by the new specification, including construction,
# native updates, prediction, and orchestration. Paths are repository relative.
unified_direct_source_records <- function(repo_root) {
  paths <- c("R/unified/covariate_state_spec.R", "R/unified/direct_regression_config.R",
    "R/unified/univar_quantile_direct.R", "R/unified/families/exdqlm_multivar_direct.R",
    "OptimalModelSLexAL.r", "kalman.cpp", "DISC_Optimal_Synth_Ranges_W.r",
    "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r", "DISC_kalman_synth.cpp",
    "DISC_kalman_synth_transfer_forecast.cpp", "R/disc_w/05_save_state.R",
    "R/calibration/direct_regression.R", "R/calibration/driver_adapters.R",
    "R/environmetrics/02_helpers_core.R", "R/environmetrics/30_univariate_and_misc.R",
    "R/unified/stages/stage_fit.R", "R/unified/stages/stage_post.R", "R/unified/stages/stage_report.R")
  # Include shared prior/input/factor/sampling helpers and every prediction
  # reader rather than relying on a manually maintained partial dependency list.
  paths <- c(paths, file.path("R", list.files(file.path(repo_root, "R"),
    pattern = "[.](R|r|cpp|h|hpp)$", recursive = TRUE, full.names = FALSE)),
    list.files(repo_root, pattern = "[.](cpp|h|hpp)$", full.names = FALSE))
  if (dir.exists(file.path(repo_root, "cpp"))) paths <- c(paths,
    file.path("cpp", list.files(file.path(repo_root, "cpp"),
      pattern = "[.](cpp|h|hpp)$", recursive = TRUE, full.names = FALSE)))
  paths <- sort(unique(paths))
  stats::setNames(lapply(paths, function(p) {
    full <- file.path(repo_root,p)
    if (!file.exists(full)) stop(sprintf("Required direct-regression source missing: %s",p),call.=FALSE)
    list(path=p,sha256=digest::digest(file=full,algo="sha256",serialize=FALSE))
  }),paths)
}

unified_direct_identity <- function(direct, repo_root) {
  if (!isTRUE(direct$enabled)) return(NULL)
  sources <- unified_direct_source_records(repo_root)
  hash <- function(x) digest::digest(jsonlite::toJSON(x,auto_unbox=TRUE,digits=NA,null="null"),algo="sha256",serialize=FALSE)
  list(identity_scope="direct_regression_configuration_and_executed_sources",
       specification=direct$settings,direct_configuration_sha256=hash(direct$settings),
       source_records=sources,source_identity_sha256=hash(sources))
}

unified_direct_check_identity <- function(expected, observed) {
  if (is.null(expected) && is.null(observed)) return(invisible(TRUE))
  if (!is.list(expected) || !is.list(observed) ||
      !identical(expected$direct_configuration_sha256,observed$direct_configuration_sha256) ||
      !identical(expected$source_identity_sha256,observed$source_identity_sha256))
    stop("Direct-regression specification or executed source identity differs from the fit receipt",call.=FALSE)
  invisible(TRUE)
}

unified_direct_fit_receipt <- function(fit_root, direct, expected = NULL) {
  path <- file.path(fit_root,"direct_regression_identity.rds")
  if (!isTRUE(direct$enabled)) {
    if (file.exists(path)) stop("A direct-regression fit receipt conflicts with the disabled model configuration",call.=FALSE)
    return(invisible(NULL))
  }
  if (!file.exists(path)) stop("Missing successful direct-regression fit identity receipt",call.=FALSE)
  saved <- readRDS(path)
  if (is.null(expected)) stop("Explicit direct-regression identity is required",call.=FALSE)
  if (!identical(saved$direct_configuration_sha256,expected$direct_configuration_sha256) ||
      !identical(saved$specification,expected$specification))
    stop("Direct-regression settings differ from the successful fit receipt",call.=FALSE)
  saved
}
