# Opt-in preparation route. Existing published results and installed packages are
# never changed here. Full-history execution is deliberately unavailable.
source(file.path("R", "model_audit", "quantile_stable_moments.R"))
source(file.path("R", "model_audit", "quantile_structured_candidate.R"))
source(file.path("R", "model_audit", "quantile_factor_engine.R"))
source(file.path("R", "model_audit", "quantile_factor_initialization.R"))

qph_enabled <- function() {
  identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")
}

qph_guard <- function(history_rows, route) {
  if (!qph_enabled()) return(invisible(NULL))
  manifest <- Sys.getenv("QUANTILE_SYNTHETIC_MANIFEST", "")
  if (!identical(Sys.getenv("QUANTILE_FACTOR_SCOPE", ""), "synthetic") ||
      !nzchar(manifest) || !file.exists(manifest)) {
    stop("The preparation factor route requires an explicit synthetic fixture; full-data fits require user approval.")
  }
  spec <- jsonlite::read_json(manifest, simplifyVector = TRUE)
  if (!identical(spec$kind, "deterministic_synthetic") ||
      length(history_rows) != 1L || !is.finite(history_rows) ||
      history_rows < 2 || history_rows > 512 ||
      !identical(as.integer(spec$history_rows), as.integer(history_rows))) {
    stop("Only matching synthetic histories of at most 512 rows are authorized by this preparation route.")
  }
  for (name in names(spec$files)) {
    path <- file.path(dirname(manifest), name)
    if (!file.exists(path) || !identical(digest::digest(file = path, algo = "sha256"), spec$files[[name]])) {
      stop("Synthetic fixture identity changed: ", name)
    }
  }
  inputs <- if (route == "U") c(UNIV_PARAMETERS_TXT="parameters.txt", UNIV_USGS_DAILY_CSV="usgs.csv",
    UNIV_RETROS_CSV="retros.csv", UNIV_COV1_ELI_CSV="eli.csv", UNIV_COV2_ONI_CSV="oni.csv",
    UNIV_NWS_FORECAST_CSV="nws.csv", UNIV_GLOFAS_FORECAST_CSV="glofas.csv",
    UNIV_PPT_CSV="ppt.csv", UNIV_SOIL_CSV="soil.csv", UNIV_PCA_CSV="pca.csv") else
    c(DISC_W_PARAMETERS_PATH="parameters.txt", DISC_W_RETROS_PATH="retros.csv",
      DISC_W_COV1_PATH="eli.csv", DISC_W_COV2_PATH="oni.csv", DISC_W_NWS_PATH="nws.csv",
      DISC_W_GLOFAS_PATH="glofas.csv", DISC_W_PRISM_PATH="ppt.csv", DISC_W_SOIL_PATH="soil.csv",
      DISC_W_PCA_PATH="pca.csv")
  inputs <- c(inputs, UNIFIED_COVARIATE_FEATURES_CSV="features.csv")
  if (!all(unname(inputs) %in% names(spec$files))) stop("Synthetic manifest omits a consumed input hash.")
  for (key in names(inputs)) {
    actual <- Sys.getenv(key, "")
    if (!nzchar(actual) || !file.exists(actual) ||
        !identical(normalizePath(actual), normalizePath(file.path(dirname(manifest), inputs[[key]]))))
      stop("Actual driver input is not the verified synthetic fixture: ", key)
  }
  if (!is.function(get0(".audit_cpp", parent.frame(), inherits=TRUE)) ||
      (route != "U" && !is.function(get0(".audit_local_nwis", parent.frame(), inherits=TRUE))) ||
      !identical(Sys.getenv(if (route=="U") "UNIV_USE_PREV" else "DISC_USE_PREV", ""), "FALSE"))
    stop("Synthetic preparation requires the offline adapter and fresh initialization.")
  invisible(NULL)
}

qph_update_from_driver <- function(frame, route, p0, bounds, prior_bounds = bounds) {
  keys <- c("y", "nn", "prior_g", "prior_s", "exps", "exps2", "sts", "sts2", "uts", "inv.uts")
  args <- mget(keys, frame, inherits = FALSE)
  optional <- c("Climate_Center", "ensembles_j", "num_mem_j", "k_forecast", "sts_f", "sts2_f", "uts_f", "inv.uts_f")
  for (key in optional) if (exists(key, frame, inherits = FALSE)) args[[key]] <- get(key, frame, inherits = FALSE)
  al <- get0(if (route == "U") "UNIV_AL_MODE" else "DISC_W_AL_MODE", frame, inherits = TRUE, ifnotfound = FALSE)
  args$p0 <- p0; args$bounds <- bounds; args$prior_bounds <- prior_bounds
  args$family <- if (isTRUE(al)) "al" else "exal"
  args$source_id <- paste0(route, "/", get0("j", frame, inherits = TRUE, ifnotfound = 1L))
  args$iteration <- get0("iter", frame, inherits = TRUE, ifnotfound = 0L)
  native_support <- qsc_native_support(p0)
  args$bounds <- c(max(bounds[1L],native_support[1L]), min(bounds[2L],native_support[2L]))
  result <- do.call(qfe_update, args)
  result$requested_support <- bounds
  result$support_adjustment <- args$bounds-bounds
  result
}

qph_store_result <- function(bundle, result, source_index, iteration, initialization = FALSE) {
  if (!qph_enabled()) return(bundle)
  requested_support <- result$requested_support
  support_adjustment <- result$support_adjustment
  previous <- if (length(bundle$factors) >= source_index) bundle$factors[[source_index]] else NULL
  result <- qfe_commit_result(result, previous_factor = previous,
    iteration = iteration, source_id = result$factor_metadata$payload$source_id, initialization = initialization)
  qfe_assert_result(result)
  fields <- c(names(result$factor_metadata$payload$moments), "entrop")
  for (field in fields) if (!is.null(result[[field]])) {
    if (is.null(bundle[[field]])) bundle[[field]] <- matrix(NA_real_, nrow(bundle$E.sigma), 1L)
    bundle[[field]][source_index, ] <- result[[field]]
  }
  if (is.null(bundle$factors)) bundle$factors <- vector("list", nrow(bundle$E.sigma))
  bundle$factors[[source_index]] <- result$factor_metadata
  bundle$support_adjustments[[source_index]] <- list(requested=requested_support,
    adjustment=support_adjustment, actual=result$factor_metadata$payload$integration_support)
  bundle$factor_method <- "structured_exal_original_v_or_exact_al_ig"
  bundle
}

qph_record_latent <- function(bundle, value, source_index, member = NULL) {
  if (!qph_enabled()) return(bundle)
  if (is.null(bundle$sampling_parameters)) bundle$sampling_parameters <- list()
  if (is.null(member)) {
    bundle$sampling_parameters[[source_index]] <- value
  } else {
    if (length(bundle$sampling_parameters) < source_index || is.null(bundle$sampling_parameters[[source_index]]))
      bundle$sampling_parameters[[source_index]] <- list()
    bundle$sampling_parameters[[source_index]][[member]] <- value
  }
  bundle
}

qph_tn_update <- function(y, exps, inv.uts, c2, c1, ca) {
  variance <- 1 / (1 + c2 * inv.uts)
  mu <- variance * (c1 * (y - exps) * inv.uts - ca)
  moments <- qsm_tn_moments(as.numeric(mu), as.numeric(variance))
  list(sts.sig2 = as.numeric(variance), sts.mu = as.numeric(mu),
    E.sts = moments$mean, E.sts2 = moments$second,
    tot.entrop = sum(moments$entropy), moment_backend = moments$backend)
}

qph_assert_bundle <- function(bundle, require_updated = TRUE) {
  if (!qph_enabled()) return(invisible(NULL))
  if (length(bundle$factors) != nrow(bundle$E.sigma) || any(vapply(bundle$factors, is.null, FALSE)))
    stop("Every source needs an actual committed factor before export or sampling.")
  for (j in seq_along(bundle$factors)) {
    if (require_updated && bundle$factors[[j]]$update_count < 1L)
      stop("Initialization alone is not an actual scale-factor update.")
    expected <- qfe_as_legacy(bundle$factors[[j]])
    for (field in c(names(bundle$factors[[j]]$payload$moments), "entrop")) {
      if (!isTRUE(all.equal(as.numeric(bundle[[field]][j, ]), as.numeric(expected[[field]]), tolerance = 1e-12)))
        stop("Committed factor differs from consumed moment: source ", j, " field ", field)
    }
  }
  invisible(NULL)
}

# Sample the loop-exit mean-field factors. Latent parameter objects are captured
# at their actual update, so this phase does not run another coordinate update.
qph_sample_scope <- function(frame, n, route) {
  val <- function(key) get(key, frame, inherits = TRUE)
  bundle <- val("new.gamsig.out"); qph_assert_bundle(bundle)
  S <- nrow(bundle$E.sigma)
  T <- if (route == "U") val("TT") else val("TT_sub")
  al <- isTRUE(val(if (route == "U") "UNIV_AL_MODE" else "DISC_W_AL_MODE"))
  sigma <- gamma <- matrix(NA_real_, S, n)
  u <- s <- array(NA_real_, c(S, T, n))
  u_f <- s_f <- if (route == "U") list() else lapply(seq_along(val("num_mem")), function(j)
    array(NA_real_, c(val("ranges")[j], val("num_mem")[j], n)))
  gig <- val("sample_gig_devroye_vector"); tn <- val("sample_truncnorm")
  draw_latent <- function(upar, spar, nt) {
    stopifnot(is.list(upar), is.list(spar))
    uu <- t(gig(n, upar$uts.lambda, upar$uts.psi, upar$uts.chi))
    ss <- if (al) matrix(0, nt, n) else t(tn(n, nt, spar$sts.mu, spar$sts.sig2))
    if (!identical(dim(uu), c(as.integer(nt), as.integer(n))) ||
        !identical(dim(ss), c(as.integer(nt), as.integer(n)))) stop("Latent draw dimensions differ")
    list(u = uu, s = ss)
  }
  for (j in seq_len(S)) {
    draws <- qfe_draw(bundle$factors[[j]], n)
    sigma[j, ] <- draws$sigma; gamma[j, ] <- draws$gamma
    one <- draw_latent(val("new.uts.out")$sampling_parameters[[j]], val("new.sts.out")$sampling_parameters[[j]], T)
    u[j, , ] <- one$u; s[j, , ] <- one$s
    if (route != "U" && j > 1L) for (member in seq_len(val("num_mem")[j-1L])) {
      one <- draw_latent(val("new.uts.out_f")$sampling_parameters[[j-1L]][[member]],
        val("new.sts.out_f")$sampling_parameters[[j-1L]][[member]], val("ranges")[j-1L])
      u_f[[j-1L]][, member, ] <- one$u; s_f[[j-1L]][, member, ] <- one$s
    }
  }
  bundle$sampled_factor_ids <- vapply(bundle$factors, function(f) f$factor_id, "")
  bundle$sampled_commit_ids <- vapply(bundle$factors, function(f) f$commit_id, "")
  bundle$sampling_factor_phase <- "loop_exit_no_terminal_refresh"
  list(samp.sigma = sigma, samp.gamma = gamma, samp.uts = u, samp.sts = s,
    samp.uts_ens = u_f, samp.sts_ens = s_f, new.gamsig.out = bundle)
}
