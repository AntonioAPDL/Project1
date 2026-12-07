# Semantic state coordinates for direct regression plus transfer effects.
# This file has no side effects: sourcing it never enables a new specification.
covariate_direct_settings <- function(constants = NULL) {
  supplied <- if (is.list(constants)) constants$direct_regression else NULL
  if (is.null(supplied)) supplied <- list()
  if (!is.list(supplied)) stop("direct_regression must be a named list", call. = FALSE)
  enabled <- supplied$enabled
  if (is.null(enabled)) {
    raw <- tolower(trimws(Sys.getenv("DIRECT_REGRESSION_ENABLED", "false")))
    if (!raw %in% c("true", "false", "1", "0")) stop("DIRECT_REGRESSION_ENABLED must be true or false", call. = FALSE)
    enabled <- raw %in% c("true", "1")
  }
  if (!is.logical(enabled) || length(enabled) != 1L || is.na(enabled)) stop("direct regression enabled must be one logical value", call. = FALSE)
  if (!enabled) return(list(enabled = FALSE, feature_names = character(), prior_variance = numeric(), discount = numeric(), specification_id = "transfer_only_v1"))
  feature_names <- supplied$feature_names
  if (is.null(feature_names)) feature_names <- trimws(strsplit(Sys.getenv("DIRECT_REGRESSION_FEATURES", ""), ",", fixed = TRUE)[[1L]])
  feature_names <- as.character(feature_names)
  if (!length(feature_names) || anyNA(feature_names) || any(!nzchar(feature_names)) || anyDuplicated(feature_names)) stop("Direct regression requires distinct explicit feature names (DIRECT_REGRESSION_FEATURES)", call. = FALSE)
  prior <- supplied$prior_variance
  if (is.null(prior)) prior <- suppressWarnings(as.numeric(Sys.getenv("DIRECT_REGRESSION_PRIOR_VARIANCE", "")))
  discount <- supplied$discount
  if (is.null(discount)) discount <- suppressWarnings(as.numeric(Sys.getenv("DIRECT_REGRESSION_DISCOUNT", "")))
  if (length(prior) != 1L || !is.finite(prior) || prior <= 0) stop("Direct regression requires an explicit finite positive prior variance", call. = FALSE)
  if (length(discount) != 1L || !is.finite(discount) || discount <= 0 || discount >= 1) stop("Direct regression requires an explicit discount strictly between zero and one; exact-static evolution is not qualified", call. = FALSE)
  list(enabled = TRUE, feature_names = feature_names, prior_variance = as.numeric(prior), discount = as.numeric(discount), specification_id = "direct_transfer_v1")
}

covariate_direct_inputs <- function(inputs, settings, history_rows, future_rows,
                                    history_candidates = c("X_hist", "X"), future_candidates = "X_future") {
  for (n in list(history_rows, future_rows)) {
    if (length(n) != 1L || !is.finite(n) || n < 0 || n != as.integer(n)) stop("Direct input row counts must be nonnegative integers", call. = FALSE)
  }
  # Future source matrices may include extra leads; only the declared horizon is read.
  if (!isTRUE(settings$enabled)) return(list(history = matrix(numeric(), history_rows, 0L), future = matrix(numeric(), future_rows, 0L), feature_names = character()))
  pick <- function(explicit_name, candidates, n, period) {
    obj <- inputs[[explicit_name]]
    if (is.null(obj)) {
      available <- candidates[vapply(candidates, function(nm) !is.null(inputs[[nm]]), logical(1))]
      if (!length(available)) stop(sprintf("No %s covariate matrix for direct regression", period), call. = FALSE)
      obj <- inputs[[available[[1L]]]]
    }
    obj <- as.matrix(obj)
    if (!is.numeric(obj) || nrow(obj) < n || is.null(colnames(obj)) || anyDuplicated(colnames(obj))) stop(sprintf("%s direct covariates require a numeric matrix with sufficient rows and unique column names", period), call. = FALSE)
    if (!all(settings$feature_names %in% colnames(obj))) stop(sprintf("Missing %s direct feature(s): %s", period, paste(setdiff(settings$feature_names, colnames(obj)), collapse = ", ")), call. = FALSE)
    ans <- obj[seq_len(n), settings$feature_names, drop = FALSE]
    if (any(!is.finite(ans))) stop(sprintf("%s direct covariates must be finite", period), call. = FALSE)
    ans
  }
  hist <- pick("X_direct_hist", history_candidates, history_rows, "historical")
  future <- pick("X_direct_future", future_candidates, future_rows, "future")
  list(history = hist, future = future, feature_names = settings$feature_names)
}

covariate_state_spec <- function(base_dim, direct_names = character(), transfer_names = character(), source_names = character(), transfer_active = TRUE) {
  if (length(base_dim) != 1L || !is.finite(base_dim) || base_dim < 1L || base_dim != as.integer(base_dim)) stop("base_dim must be a positive integer", call. = FALSE)
  validate_names <- function(x, what) {
    if (!is.character(x) || anyNA(x) || any(!nzchar(x)) || anyDuplicated(x)) stop(sprintf("%s names must be distinct nonempty strings", what), call. = FALSE)
    x
  }
  direct_names <- validate_names(direct_names, "Direct feature")
  transfer_names <- validate_names(transfer_names, "Transfer feature")
  source_names <- validate_names(source_names, "Source")
  if (length(transfer_active) != 1L || is.na(transfer_active) || !is.logical(transfer_active)) stop("transfer_active must be one logical value", call. = FALSE)
  pos <- 0L
  take <- function(n) { if (!n) return(integer()); ans <- seq.int(pos + 1L, pos + n); pos <<- pos + n; ans }
  theta <- take(base_dim); beta <- take(length(direct_names))
  zeta <- if (transfer_active) take(1L) else integer()
  psi <- if (transfer_active) take(length(transfer_names)) else integer()
  delta <- stats::setNames(lapply(source_names, function(src) take(base_dim)), source_names)
  state_names <- c(paste0("theta:", seq_len(base_dim)), if (length(direct_names)) paste0("beta:", direct_names),
                   if (transfer_active) c("zeta", if (length(transfer_names)) paste0("psi:", transfer_names)),
                   unlist(lapply(source_names, function(src) paste0("delta:", src, ":", seq_len(base_dim))), use.names = FALSE))
  if (anyDuplicated(state_names) || length(state_names) != pos) stop("Nonunique or inconsistent semantic state coordinates", call. = FALSE)
  list(state_dim = as.integer(pos), state_names = state_names, base_dim = as.integer(base_dim), direct_names = direct_names, transfer_names = transfer_names, source_names = source_names,
       idx_theta = theta, idx_beta = beta, idx_zeta = zeta, idx_psi = psi, idx_transfer = c(zeta, psi), idx_delta = delta, transfer_active = transfer_active)
}

covariate_state_projection <- function(from, to) {
  idx <- match(to$state_names, from$state_names)
  if (anyNA(idx)) stop("Cannot project to absent semantic state coordinates", call. = FALSE)
  out <- matrix(0, nrow = to$state_dim, ncol = from$state_dim)
  out[cbind(seq_along(idx), idx)] <- 1
  out
}

covariate_state_loading <- function(spec, base_loading, direct_row = numeric(), source = NULL) {
  if (length(base_loading) != spec$base_dim || any(!is.finite(base_loading))) stop("Invalid base loading", call. = FALSE)
  if (length(direct_row) != length(spec$idx_beta) || any(!is.finite(direct_row))) stop("Invalid direct covariate loading", call. = FALSE)
  h <- numeric(spec$state_dim); h[spec$idx_theta] <- base_loading; h[spec$idx_beta] <- direct_row
  if (spec$transfer_active) h[spec$idx_zeta] <- 1
  if (!is.null(source)) {
    if (!source %in% spec$source_names) stop("Unknown source discrepancy", call. = FALSE)
    h[spec$idx_delta[[source]]] <- base_loading
  }
  h
}

# A source-local owner keeps the helper bindings out of a family's public API.
# CALIBRATION_CODE_ROOT supports jobs launched from external runtime directories.
covariate_state_find_file <- function(repo_root = Sys.getenv("CALIBRATION_CODE_ROOT", "")) {
  roots <- unique(c(repo_root, getwd(), dirname(getwd()), dirname(dirname(getwd())), dirname(dirname(dirname(getwd())))))
  paths <- file.path(roots[nzchar(roots)], "R", "unified", "covariate_state_spec.R")
  found <- paths[file.exists(paths)]
  if (!length(found)) stop("Cannot locate R/unified/covariate_state_spec.R; set CALIBRATION_CODE_ROOT", call. = FALSE)
  normalizePath(found[[1L]], mustWork = TRUE)
}
