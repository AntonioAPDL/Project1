#!/usr/bin/env Rscript
# Bounded fixed-latent Gaussian state checks for the actual M-T0/M-T1 native
# AL/exAL update. No real inputs, parameter optimization or production fits.
source("R/unified/covariate_state_spec.R")
source("R/unified/families/exdqlm_multivar_direct.R")
numerical_comparisons <- 0L
close_to <- function(x, y, label, tol = 2e-7) {
  numerical_comparisons <<- numerical_comparisons + 1L
  if (!identical(dim(x), dim(y)) || length(x) != length(y) || any(!is.finite(x)) || max(abs(x - y)) > tol) stop(label)
}
fixture <- function(keep, direct = TRUE) {
  p <- 1L; J <- 2L; TT <- 4L; ranges <- c(4L, 2L); ppx <- 2L
  X <- matrix(c(.2, -.4, .7, .3), TT, 1L, dimnames = list(NULL, "rain"))
  Xf <- matrix(c(.8, -.1, .4, -.6), 4L, 1L, dimnames = list(NULL, "rain"))
  Z <- cbind(rain = X[, 1L], soil = c(.1, .8, -.2, .4))
  Zf <- cbind(rain = Xf[, 1L], soil = c(-.3, .4, .9, -.5))
  G <- array(diag(5L), c(5L, 5L, TT)); F <- array(0, c(5L, 3L, TT))
  for (tt in seq_len(TT)) {
    G[4L, 4L, tt] <- .73; G[4L, 5L, tt] <- X[tt, 1L]
    F[1L, , tt] <- 1; F[4L, , tt] <- 1; F[2L, 2L, tt] <- 1; F[3L, 3L, tt] <- 1
  }
  model <- list(GG = G, FF = F, m0 = c(.1, -.1, .2, 0, .1), C0 = diag(5L) + matrix(.05, 5L, 5L))
  Gf <- Ff <- vector("list", 2L)
  for (s in 1:2) {
    d <- 4L - s; n <- 3L - s
    Gbase <- diag(d); Fbase <- matrix(0, d, n); Fbase[1L, ] <- 1
    for (j in seq_len(n)) Fbase[j + 1L, j] <- 1
    if (keep) {
      Gf[[s]] <- array(0, c(d + 2L, d + 2L, 2L))
      Ff[[s]] <- rbind(Fbase, rep(1, n), rep(0, n))
      for (tt in 1:2) {
        Gf[[s]][, , tt] <- disc_direct_prefix_matrix(matrix(c(.73, 0, Xf[(s - 1L) * 2L + tt, 1L], 1), 2L), Gbase)[c(3:(d + 2L), 1:2), c(3:(d + 2L), 1:2)]
      }
    } else { Gf[[s]] <- Gbase; Ff[[s]] <- Fbase }
  }
  df <- diag(.02, 5L); nf <- if (keep) 5L else 3L
  ffdf <- array(rep(diag(.02, nf), 2L), c(nf, nf, 2L))
  if (direct) {
    settings <- list(enabled = TRUE, feature_names = c("rain", "soil"), prior_variance = .7, discount = .995, specification_id = "direct_transfer_v1")
    aug <- disc_direct_extend_multivar(model, df, df, ffdf, ffdf, Gf, Ff,
      list(history = Z, future = Zf, transfer_history = X, source_names = c("glofas", "nws")), settings, p, J, ppx, ranges, 10L, keep)
    model <- aug$model; df <- aug$ex_df; ffdf <- aug$forecast_df; Gf <- aug$forecast_G; Ff <- aug$forecast_F; rd <- 2L
  } else { aug <- NULL; rd <- 0L }
  dims <- rd + p * 3:2 + if (keep) ppx else 0L
  W <- lapply(dims, function(d) array(rep(diag(.04, d) + matrix(.002, d, d), 2L), c(d, d, 2L)))
  args <- list(GG = model$GG, m0 = as.numeric(model$m0), C0 = model$C0,
    ex_f = matrix(.03, 3L, TT), ex_q = array(rep(diag(.3, 3L), TT), c(3L, 3L, TT)), FF = model$FF,
    y = matrix(c(.3, .1, -.2, .4, .5, -.1, .6, .2, .7, -.1, .3, .4), 3L),
    ex_df_mat = df, ex_df_mat_k = df, Ones = matrix(1, nrow(df), nrow(df)),
    p = p, J = J, ppx = ppx, TT = TT, k = 10L, dM = 1L,
    GG_list_ens = Gf, FF_list_ens = Ff,
    ex_f_list_ens = list(matrix(.02, 3L, 2L), matrix(-.01, 2L, 2L)),
    ex_q_list_ens = list(array(rep(diag(.25, 3L), 2L), c(3L, 3L, 2L)), array(rep(diag(.25, 2L), 2L), c(2L, 2L, 2L))),
    ex_df_mat_list_ens = ffdf, ex_df_mat_k_list_ens = ffdf,
    y_list_ens = list(matrix(c(.1, .3, -.2, .4, .1, .6), 3L), matrix(c(.5, .2, -.1, .4), 2L)),
    k_ens = ranges, Ones_ens = matrix(1, dims[1L], dims[1L]), tot_ens = 3L, num_mem = c(2L, 1L),
    W_list_ens = W, forecast_cov_epsilon = 20, direct_dim = rd)
  list(args = args, augmentation = aug, keep = keep, dimensions = dims)
}

# Independent variable-dimension Kalman/RTS recursion. The only dimension
# information is the declared native names; no native p/head-tail formula is used.
reference <- function(case) {
  a <- case$args; TT <- a$TT; N <- TT + 4L; r <- a$direct_dim
  names_hist <- if (r) case$augmentation$metadata$native_state_names else c("theta:1", "delta:source1:1", "delta:source2:1", "zeta", "psi:rain")
  f_names <- if (r) case$augmentation$metadata$forecast_state_names else lapply(2:1, function(j) c("theta:1", paste0("delta:source", seq_len(j), ":1"), if (case$keep) c("zeta", "psi:rain")))
  A <- H <- Q <- obs <- V <- offset <- vector("list", N)
  previous_names <- names_hist
  for (tt in seq_len(TT)) {
    A[[tt]] <- a$GG[, , tt]; H[[tt]] <- a$FF[, , tt]
    obs[[tt]] <- a$y[, tt]; V[[tt]] <- a$ex_q[, , tt]; offset[[tt]] <- a$ex_f[, tt]
  }
  for (s in 1:2) for (lead in 1:2) {
    tt <- TT + (s - 1L) * 2L + lead; active <- f_names[[s]]
    from <- if (lead == 1L) previous_names else active
    projection <- matrix(0, length(active), length(from)); projection[cbind(seq_along(active), match(active, from))] <- 1
    G <- disc_direct_loading_at(a$GG_list_ens[[s]], lead)
    A[[tt]] <- G %*% projection
    load <- disc_direct_loading_at(a$FF_list_ens[[s]], lead)
    repeats <- rep(seq_len(ncol(load)), a$num_mem[seq_len(ncol(load))])
    H[[tt]] <- load[, repeats, drop = FALSE]
    Q[[tt]] <- a$W_list_ens[[s]][, , lead]
    obs[[tt]] <- a$y_list_ens[[s]][, lead]; V[[tt]] <- a$ex_q_list_ens[[s]][, , lead]; offset[[tt]] <- a$ex_f_list_ens[[s]][, lead]
    if (lead == 2L) previous_names <- active
  }
  fm <- fC <- pred <- prior <- vector("list", N); m <- a$m0; C <- a$C0
  for (tt in seq_len(N)) {
    pred[[tt]] <- as.numeric(A[[tt]] %*% m); P <- A[[tt]] %*% C %*% t(A[[tt]])
    if (tt <= TT) Q[[tt]] <- P * a$ex_df_mat
    prior[[tt]] <- P + Q[[tt]]
    gain <- prior[[tt]] %*% H[[tt]] %*% solve(crossprod(H[[tt]], prior[[tt]] %*% H[[tt]]) + V[[tt]])
    m <- as.numeric(pred[[tt]] + gain %*% (obs[[tt]] - offset[[tt]] - crossprod(H[[tt]], pred[[tt]])))
    C <- prior[[tt]] - gain %*% t(H[[tt]]) %*% prior[[tt]]
    fm[[tt]] <- m; fC[[tt]] <- C
  }
  sm <- fm; sC <- fC
  for (tt in (N - 1L):1L) {
    B <- fC[[tt]] %*% t(A[[tt + 1L]]) %*% solve(prior[[tt + 1L]])
    sm[[tt]] <- as.numeric(fm[[tt]] + B %*% (sm[[tt + 1L]] - pred[[tt + 1L]]))
    sC[[tt]] <- fC[[tt]] + B %*% (sC[[tt + 1L]] - prior[[tt + 1L]]) %*% t(B)
  }
  list(fm = fm, fC = fC, sm = sm, sC = sC)
}

# A transfer level with zero transfer regressors has no phantom psi coordinate.
for (keep in c(FALSE, TRUE)) {
  model0 <- list(GG = array(rep(diag(3L), 2L), c(3L, 3L, 2L)),
    FF = array(rep(matrix(c(1, 0, 1, 1, 1, 1), 3L), 2L), c(3L, 2L, 2L)),
    m0 = numeric(3L), C0 = diag(3L))
  d0 <- if (keep) 3L else 2L
  Z0 <- matrix(c(.1, .4), 2L, 1L, dimnames = list(NULL, "rain"))
  aug0 <- disc_direct_extend_multivar(model0, diag(.01, 3L), diag(.01, 3L),
    array(rep(diag(.01, d0), 2L), c(d0, d0, 2L)), array(rep(diag(.01, d0), 2L), c(d0, d0, 2L)),
    list(diag(d0)), list(matrix(1, d0, 1L)), list(history = Z0, future = Z0,
      transfer_history = matrix(numeric(), 2L, 0L), source_names = "glofas"),
    list(enabled = TRUE, feature_names = "rain", prior_variance = .7, discount = .995),
    1L, 1L, 1L, 2L, 10L, keep)
  stopifnot(length(aug0$metadata$native_state_names) == 4L,
    !any(grepl("^psi:", aug0$metadata$native_state_names)),
    length(aug0$metadata$forecast_state_names[[1L]]) == if (keep) 4L else 3L)
}

cache <- Sys.getenv("DIRECT_NATIVE_TEST_CACHE", "/tmp/multi_direct_native_cache")
for (keep in c(FALSE, TRUE)) {
  sourcefile <- if (keep) "DISC_kalman_synth_transfer_forecast.cpp" else "DISC_kalman_synth.cpp"
  env <- new.env(parent = globalenv()); Rcpp::sourceCpp(sourcefile, env = env, cacheDir = cache)
  run <- function(case) {
    out <- do.call(env$DISC_update_theta_synth_cpp_W, case$args)
    for (s in 1:2) {
      for (nm in c("sm_ens", "fm_ens")) out[[nm]][[s]] <- array(out[[nm]][[s]], c(case$dimensions[s], 1L, 2L))
      for (nm in c("sC_ens", "fC_ens")) out[[nm]][[s]] <- array(out[[nm]][[s]], c(case$dimensions[s], case$dimensions[s], 2L))
    }
    out
  }
  for (direct in c(FALSE, TRUE)) {
    case <- fixture(keep, direct); got <- run(case); ref <- reference(case)
    for (tt in 1:4) {
      close_to(as.numeric(got$fm[, tt]), ref$fm[[tt]], "historical filtering mean")
      close_to(got$fC[, , tt], ref$fC[[tt]], "historical filtering covariance")
      close_to(as.numeric(got$sm[, tt]), ref$sm[[tt]], "historical smoothing mean")
      close_to(got$sC[, , tt], ref$sC[[tt]], "historical smoothing covariance")
    }
    for (s in 1:2) for (lead in 1:2) {
      tt <- 4L + 2L * (s - 1L) + lead
      close_to(as.numeric(got$sm_ens[[s]][, 1L, lead]), ref$sm[[tt]], "forecast smoothing mean")
      close_to(got$sC_ens[[s]][, , lead], ref$sC[[tt]], "forecast smoothing covariance")
    }
    if (direct) {
      meta <- case$augmentation$metadata
      stopifnot(identical(meta$transfer_persistence, .73), length(grep("^beta:", meta$native_state_names)) == 2L,
        all(vapply(meta$forecast_state_names, function(nms) sum(grepl("^beta:", nms)) == 2L, logical(1))),
        all(vapply(meta$forecast_state_names, function(nms) any(nms == "zeta") == keep, logical(1))))
      moments <- disc_direct_location_moments(case$args$FF_list_ens[[1L]], matrix(got$sm_ens[[1L]], nrow = case$dimensions[1L]), got$sC_ens[[1L]])
      H <- disc_direct_loading_at(case$args$FF_list_ens[[1L]], 2L)
      close_to(as.numeric(moments$variance[, 2L]), diag(crossprod(H, ref$sC[[6L]] %*% H)), "full cross-covariance loading variance")
      changed <- case; changed$args$FF_list_ens[[1L]][1L, , 2L] <- changed$args$FF_list_ens[[1L]][1L, , 2L] + 2
      stopifnot(max(abs(run(changed)$sm - got$sm)) > 1e-4)
      unavailable <- case; unavailable$args$FF_list_ens[[1L]] <- unavailable$args$FF_list_ens[[1L]][, , 1L, drop = FALSE]
      stopifnot(inherits(try(run(unavailable), silent = TRUE), "try-error"))
    } else {
      omitted <- case$args; omitted$direct_dim <- NULL
      close_to(got$sm, do.call(env$DISC_update_theta_synth_cpp_W, omitted)$sm, "r=0 optional-argument equivalence", 0)
      # Optional archived pre-extension source checks disabled old-model parity.
      baseline <- Sys.getenv("DIRECT_NATIVE_BASELINE_DIR", "")
      if (nzchar(baseline)) {
        old <- new.env(parent = globalenv()); Rcpp::sourceCpp(file.path(baseline, sourcefile), env = old, cacheDir = cache)
        original <- do.call(old$DISC_update_theta_synth_cpp_W, omitted)
        for (s in 1:2) {
          for (nm in c("sm_ens", "fm_ens")) original[[nm]][[s]] <- array(original[[nm]][[s]], c(case$dimensions[s], 1L, 2L))
          for (nm in c("sC_ens", "fC_ens")) original[[nm]][[s]] <- array(original[[nm]][[s]], c(case$dimensions[s], case$dimensions[s], 2L))
        }
        for (nm in c("sm", "sC", "fm", "fC", "elbo.part", "elbo.part_ens")) close_to(got[[nm]], original[[nm]], paste("legacy baseline", nm), 0)
        for (s in 1:2) for (nm in c("sm_ens", "sC_ens", "fm_ens", "fC_ens")) close_to(got[[nm]][[s]], original[[nm]][[s]], paste("legacy baseline", nm), 0)
      }
    }
    cat(sprintf("PASS %s direct=%s fixed-latent filtering/smoothing/projection checks\n", if (keep) "M-T1" else "M-T0", direct))
  }
}
cat(sprintf("All bounded multivariate direct-regression native checks passed (%d numerical comparisons plus structure/rejection assertions).\n", numerical_comparisons))
