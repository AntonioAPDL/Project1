# Direct regression for the native multivariate AL/exAL routes.
# Native ordering is beta, theta, source discrepancies, transfer. A named
# permutation connects it to the common semantic contract; p remains unchanged.
disc_direct_prefix_matrix <- function(x, block) {
  x <- as.matrix(x); block <- as.matrix(block)
  out <- matrix(0, nrow(block) + nrow(x), ncol(block) + ncol(x))
  out[seq_len(nrow(block)), seq_len(ncol(block))] <- block
  out[nrow(block) + seq_len(nrow(x)), ncol(block) + seq_len(ncol(x))] <- x
  out
}

disc_direct_prefix_transition <- function(x, r) {
  dims <- dim(x)
  if (length(dims) == 2L) return(disc_direct_prefix_matrix(x, diag(r)))
  if (length(dims) != 3L) stop("Transition must be a matrix or 3D array", call. = FALSE)
  out <- array(0, c(dims[1L] + r, dims[2L] + r, dims[3L]))
  for (t in seq_len(dims[3L])) out[, , t] <- disc_direct_prefix_matrix(x[, , t], diag(r))
  out
}

disc_direct_prefix_loading <- function(x, features) {
  features <- as.matrix(features); dims <- dim(x); r <- ncol(features)
  if (!length(dims) %in% c(2L, 3L) || any(!is.finite(features))) stop("Invalid direct loading inputs", call. = FALSE)
  if (length(dims) == 3L && dims[3L] != nrow(features)) stop("Direct loading horizon mismatch", call. = FALSE)
  out <- array(0, c(dims[1L] + r, dims[2L], nrow(features)))
  for (t in seq_len(nrow(features))) {
    out[seq_len(r), , t] <- matrix(features[t, ], nrow = r, ncol = dims[2L])
    out[r + seq_len(dims[1L]), , t] <- if (length(dims) == 3L) x[, , t] else x
  }
  out
}

# Return a loading with dimensions preserved even for one series or one state.
disc_direct_loading_at <- function(x, lead) {
  dims <- dim(x)
  if (length(dims) == 2L) return(x)
  if (length(dims) != 3L || lead < 1L || lead > dims[3L]) stop("Unavailable forecast observation loading", call. = FALSE)
  matrix(x[, , lead], nrow = dims[1L], ncol = dims[2L])
}

disc_direct_location_moments <- function(loadings, means, covariances) {
  means <- as.matrix(means); horizon <- ncol(means)
  nseries <- dim(loadings)[2L]
  exps <- vars <- matrix(0, nseries, horizon)
  for (lead in seq_len(horizon)) {
    H <- disc_direct_loading_at(loadings, lead)
    exps[, lead] <- as.numeric(crossprod(H, means[, lead]))
    vars[, lead] <- diag(crossprod(H, covariances[, , lead] %*% H))
  }
  list(mean = exps, variance = vars, second = exps^2 + vars)
}

# All numerical controls are explicit arguments; this constructor selects none.
disc_direct_extend_multivar <- function(model, ex_df, ex_df_k, forecast_df,
  forecast_df_k, forecast_G, forecast_F, inputs, settings, p, J, ppx, ranges, k,
  keep_transfer) {
  if (!isTRUE(settings$enabled)) stop("Call direct extension only when enabled", call. = FALSE)
  settings <- covariate_direct_settings(list(direct_regression = settings))
  if (!is.logical(keep_transfer) || length(keep_transfer) != 1L || is.na(keep_transfer)) stop("keep_transfer must be an explicit logical value", call. = FALSE)
  Z <- inputs$history; Zf <- inputs$future; r <- ncol(Z)
  if (!is.matrix(Z) || !is.matrix(Zf) || !identical(colnames(Z), settings$feature_names) ||
      !identical(colnames(Zf), settings$feature_names) || any(!is.finite(c(Z, Zf)))) stop("Direct designs must follow the declared finite feature order", call. = FALSE)
  if (!r || nrow(Z) != dim(model$FF)[3L] || ncol(Zf) != r || nrow(Zf) != max(ranges)) stop("Invalid direct design dimensions", call. = FALSE)
  model$FF <- disc_direct_prefix_loading(model$FF, Z)
  model$GG <- disc_direct_prefix_transition(model$GG, r)
  model$m0 <- c(rep(0, r), model$m0)
  model$C0 <- disc_direct_prefix_matrix(model$C0, diag(settings$prior_variance, r))
  df <- matrix((1 - settings$discount) / settings$discount, r, r)
  df_k <- matrix((1 - settings$discount^k) / settings$discount^k, r, r)
  ex_df <- disc_direct_prefix_matrix(ex_df, df)
  ex_df_k <- disc_direct_prefix_matrix(ex_df_k, df_k)
  extend_df <- function(x, block) {
    dims <- dim(x); out <- array(0, c(dims[1L] + r, dims[2L] + r, dims[3L]))
    for (s in seq_len(dims[3L])) out[, , s] <- disc_direct_prefix_matrix(x[, , s], block)
    out
  }
  forecast_df <- extend_df(forecast_df, df)
  forecast_df_k <- extend_df(forecast_df_k, df_k)
  horizons <- rev(ranges - c(tail(ranges, -1L), 0L)); start <- 1L
  for (s in seq_len(J)) {
    rows <- start + seq_len(horizons[s]) - 1L
    forecast_G[[s]] <- disc_direct_prefix_transition(forecast_G[[s]], r)
    forecast_F[[s]] <- disc_direct_prefix_loading(forecast_F[[s]], Zf[rows, , drop = FALSE])
    start <- start + horizons[s]
  }
  source_names <- inputs$source_names
  if (!is.character(source_names) || length(source_names) != J || anyNA(source_names) || any(!nzchar(source_names)) || anyDuplicated(source_names)) stop("Declare the ordered source_names for multivariate direct states", call. = FALSE)
  transfer_names <- if (ppx) colnames(inputs$transfer_history) else character()
  if (ppx && (is.null(transfer_names) || length(transfer_names) != ppx - 1L)) transfer_names <- if (ppx > 1L) paste0("x", seq_len(ppx - 1L)) else character()
  spec <- covariate_state_spec(p, settings$feature_names, transfer_names, source_names, transfer_active = ppx > 0L)
  native_names <- c(paste0("beta:", settings$feature_names), paste0("theta:", seq_len(p)),
    unlist(lapply(source_names, function(src) paste0("delta:", src, ":", seq_len(p))), use.names = FALSE),
    if (ppx) c("zeta", if (length(transfer_names)) paste0("psi:", transfer_names)))
  map <- match(spec$state_names, native_names)
  if (anyNA(map) || anyDuplicated(map)) stop("Invalid native direct state map", call. = FALSE)
  names(model$m0) <- native_names
  forecast_names <- lapply(seq_len(J), function(s) {
    sources <- source_names[seq_len(J - s + 1L)]
    c(paste0("beta:", settings$feature_names), paste0("theta:", seq_len(p)),
      unlist(lapply(sources, function(src) paste0("delta:", src, ":", seq_len(p))), use.names = FALSE),
      if (keep_transfer && ppx) c("zeta", if (length(transfer_names)) paste0("psi:", transfer_names)))
  })
  base_gauge <- as.numeric(model$FF[r + seq_len(p), 1L, 1L])
  gauge_forecast <- lapply(seq_len(J), function(s) {
    n <- length(forecast_names[[s]]); h <- matrix(0, horizons[s], n)
    rows <- sum(head(horizons, s - 1L)) + seq_len(horizons[s])
    h[, seq_len(r)] <- Zf[rows, , drop = FALSE]
    h[, r + seq_len(p)] <- matrix(base_gauge, horizons[s], p, byrow = TRUE)
    if (keep_transfer && ppx) h[, n - ppx + 1L] <- 1
    h
  })
  list(model = model, ex_df = ex_df, ex_df_k = ex_df_k, forecast_df = forecast_df,
    forecast_df_k = forecast_df_k, forecast_G = forecast_G, forecast_F = forecast_F,
    direct_dim = r, metadata = list(specification_id = settings$specification_id,
      settings = settings, transfer_persistence = if (ppx > 0L) {
        zeta <- match("zeta", native_names)
        path <- as.numeric(model$GG[zeta, zeta, ])
        if (any(!is.finite(path)) || any(path != path[1L])) stop("A single transfer persistence requires a finite constant historical transition", call. = FALSE)
        tail(path, 1L)
      } else NULL,
      semantic_spec = spec, native_state_names = native_names,
      canonical_from_native = map, forecast_state_names = forecast_names,
      gauge_loadings_history = t(matrix(model$FF[, 1L, ], nrow = length(native_names))),
      gauge_loadings_forecast = gauge_forecast, transfer_forecast_active = keep_transfer))
}
