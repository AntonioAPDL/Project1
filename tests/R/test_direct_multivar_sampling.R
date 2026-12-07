#!/usr/bin/env Rscript
# Extract each actual final-segment sampler without executing a fitting driver.
extract_sampler <- function(path, environment) {
  tree <- parse(path)
  owners <- Filter(function(x) is.call(x) && is.symbol(x[[1L]]) && as.character(x[[1L]]) %in% c("<-", "=") && identical(x[[2L]], as.name("objective_deltas")), as.list(tree))
  stopifnot(length(owners) == 1L)
  found <- list()
  walk <- function(x) {
    if (!is.call(x) && !is.expression(x)) return()
    if (is.call(x) && is.symbol(x[[1L]]) && as.character(x[[1L]]) %in% c("<-", "=") &&
        identical(x[[2L]], as.name("mvnorm_sampler_vectorized"))) {
      found[[length(found) + 1L]] <<- x
      return()
    }
    if (is.call(x) && identical(x[[1L]], as.name("function"))) return()
    for (i in seq_along(x)) if (i > 1L && !identical(x[[i]], quote(expr = ))) walk(x[[i]])
  }
  walk(owners[[1L]][[3L]][[3L]])
  stopifnot(length(found) == 1L)
  eval(found[[1L]], environment)
  environment$mvnorm_sampler_vectorized
}
for (path in c("DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")) {
  for (p in c(1L, 3L)) for (draws in c(1L, 5L)) {
    e <- new.env(parent = baseenv()); e$DISC_DIRECT_DIM <- 2L; call_id <- 0L
    witness <- matrix(seq_len(draws * p), nrow = draws, ncol = p)
    e$mvrnorm <- function(n, mu, Sigma) { call_id <<- call_id + 1L; witness + call_id * 100 }
    sampler <- extract_sampler(path, e)
    mu <- matrix(0, p, 2L); S <- array(rep(diag(p), 2L), c(p, p, 2L))
    got <- sampler(mu, S, draws)
    stopifnot(identical(dim(got), c(p, 2L, draws)),
      identical(as.numeric(got[, 1L, ]), as.numeric(t(witness + 100))),
      identical(as.numeric(got[, 2L, ]), as.numeric(t(witness + 200))))
    # The disabled branch preserves the previous assignment exactly.
    e$DISC_DIRECT_DIM <- 0L; call_id <- 0L; legacy <- sampler(mu, S, draws)
    expected <- array(0, c(p, 2L, draws)); expected[, 1L, ] <- witness + 100; expected[, 2L, ] <- witness + 200
    stopifnot(identical(legacy, expected))
  }
  e <- new.env(parent = baseenv()); e$DISC_DIRECT_DIM <- 2L; e$mvrnorm <- MASS::mvrnorm
  sampler <- extract_sampler(path, e); set.seed(721)
  mu <- matrix(c(3, -2, .5), 3L, 1L)
  S <- matrix(c(1, .3, -.1, .3, .6, .2, -.1, .2, .8), 3L)
  got <- matrix(sampler(mu, array(S, c(3L, 3L, 1L)), 50000L), 3L)
  stopifnot(max(abs(rowMeans(got) - mu[, 1L])) < .025,
    max(abs(stats::cov(t(got)) - S)) < .025)
  cat("PASS actual final-segment sampler layout, disabled parity and Gaussian mean/covariance: ", path, "\n", sep = "")
}
