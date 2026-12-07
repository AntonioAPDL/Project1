# Complete starting factors for the explicit preparation route. Source after
# quantile_factor_engine.R and quantile_driver_hooks.R. The caller must first
# pass qph_guard(); this helper never loads data or authorizes a fit.
#
# These are arbitrary, history-only initial coordinates. In particular an M
# source's future members do not enter this starting factor. The first ordinary
# update may include those members and increments the update count from zero.

qph_factor_supports <- function(frame, route) {
  if (!is.environment(frame) || !route %in% c("U", "drop", "keep"))
    stop("Initialization needs a driver environment and route U/drop/keep.", call. = FALSE)
  val <- function(name) get(name, frame, inherits = TRUE)
  prior <- as.numeric(c(val("L"), val("U")))
  requested <- if (route == "U") as.numeric(c(val("LL"), val("UU"))) else prior
  native <- qsc_native_support(val("p0"))
  actual <- c(max(requested[1L], native[1L]), min(requested[2L], native[2L]))
  if (length(prior) != 2L || length(requested) != 2L ||
      any(!is.finite(c(prior, requested, actual))) ||
      diff(prior) <= 0 || diff(requested) <= 0 || diff(actual) <= 0 ||
      actual[1L] < prior[1L] || actual[2L] > prior[2L])
    stop("Initialization has invalid prior or integration support.", call. = FALSE)
  list(integration_support = actual, prior_support = prior,
    requested_support = requested, native_support = native,
    adjustment = actual - requested)
}

qph_initialize_bundle <- function(bundle, frame, route) {
  if (!is.environment(frame) || !route %in% c("U", "drop", "keep"))
    stop("Initialization needs a driver environment and route U/drop/keep.", call. = FALSE)
  if (!qph_enabled()) return(bundle)
  if (!is.list(bundle) || !is.matrix(bundle$E.sigma) || ncol(bundle$E.sigma) != 1L ||
      nrow(bundle$E.sigma) < 1L)
    stop("Initialization needs the source-by-one scale bundle.", call. = FALSE)
  if (length(bundle$factors) && any(!vapply(bundle$factors, is.null, logical(1L))))
    stop("History-only initialization cannot replace an existing factor.", call. = FALSE)
  val <- function(name) get(name, frame, inherits = TRUE)
  sources <- nrow(bundle$E.sigma)
  nn <- val(if (route == "U") "TT" else "TT_sub")
  if (length(nn) != 1L || !is.finite(nn) || nn < 1L || nn != as.integer(nn))
    stop("Initialization history length must be a positive integer.", call. = FALSE)
  nn <- as.integer(nn)
  support <- qph_factor_supports(frame, route)
  theta <- val("new.theta.out"); s <- val("new.sts.out"); v <- val("new.uts.out")
  arrays <- list(y = val("y"), exps = theta$exps, exps2 = theta$exps2,
    sts = s$E.sts, sts2 = s$E.sts2, uts = v$E.uts, inv.uts = v$E.inv.uts)
  for (name in names(arrays)) {
    x <- arrays[[name]]
    if (!is.matrix(x) || nrow(x) != sources || ncol(x) < nn ||
        any(!is.finite(x[, seq_len(nn), drop = FALSE])))
      stop("Initialization has incomplete historical array: ", name, call. = FALSE)
  }
  pg <- val("PriorGamma"); ps <- val("PriorSigma")
  if (!is.matrix(pg) || !is.matrix(ps) ||
      !identical(dim(pg), c(sources, 3L)) || !identical(dim(ps), c(sources, 2L)))
    stop("Initialization needs the fixed prior row for every source.", call. = FALSE)
  al <- isTRUE(val(if (route == "U") "UNIV_AL_MODE" else "DISC_W_AL_MODE"))
  kind <- "arbitrary_history_only_initialization"
  for (j in seq_len(sources)) {
    args <- lapply(arrays, function(x) as.numeric(x[j, seq_len(nn)]))
    args$nn <- nn; args$prior_g <- pg[j, ]; args$prior_s <- ps[j, ]
    args$p0 <- val("p0"); args$bounds <- support$integration_support
    args$prior_bounds <- support$prior_support
    args$family <- if (al) "al" else "exal"
    args$Climate_Center <- FALSE
    args$source_id <- paste0(route, "/", j); args$iteration <- 0L
    initial <- do.call(qfe_update, args)
    # Provenance belongs to the immutable payload, rather than an annotation
    # that could accidentally suggest an ordinary member-inclusive update.
    payload <- initial$factor_metadata$payload
    payload$initialization <- list(kind = kind, route = route, source_index = j,
      historical_count = nn, future_member_count = 0L)
    initial <- qfe_as_legacy(qfe_new_factor(payload), require_committed = FALSE)
    initial$requested_support <- support$requested_support
    initial$support_adjustment <- support$adjustment
    bundle <- qph_store_result(bundle, initial, source_index = j,
      iteration = 0L, initialization = TRUE)
  }
  counts <- vapply(bundle$factors, function(f) f$update_count, integer(1L))
  if (any(counts != 0L) ||
      any(!vapply(bundle$factors, function(f) identical(f$commit_status, "initialization"), logical(1L))))
    stop("History-only initialization was counted as a coordinate update.", call. = FALSE)
  bundle$factor_initialization <- list(kind = kind, route = route,
    historical_count_per_source = rep(nn, sources), future_member_count_per_source = rep(0L, sources),
    update_count_per_source = counts, ordinary_updates = 0L,
    integration_support = support$integration_support, prior_support = support$prior_support,
    requested_support = support$requested_support, support_adjustment = support$adjustment,
    factor_ids = vapply(bundle$factors, function(f) f$factor_id, character(1L)),
    commit_ids = vapply(bundle$factors, function(f) f$commit_id, character(1L)))
  bundle
}
