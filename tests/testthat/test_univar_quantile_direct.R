root_u_direct <- normalizePath(testthat::test_path("..", ".."))
source(file.path(root_u_direct, "R/unified/covariate_state_spec.R"))
source(file.path(root_u_direct, "R/unified/univar_quantile_direct.R"))

u_direct_fixture <- function(J = 0L, Tn = 15L, H = 4L) {
  p <- 2L; m <- 2L; d <- p * (J+1L) + 1L + m
  X <- cbind(ppt = seq(-.4, .6, length.out = Tn), soil = sin(seq_len(Tn)))
  Xf <- cbind(ppt = c(.2, -.6, .7, .1), soil = c(.8, .1, -.5, .4))[seq_len(H), , drop = FALSE]
  F <- array(0, c(d, J+1L, Tn)); G <- array(0, c(d, d, Tn))
  for (t in seq_len(Tn)) {
    F[seq_len(p), , t] <- matrix(c(1, .5), p, J+1L)
    for (j in seq_len(J)) F[p*j+seq_len(p), j+1L, t] <- c(1, .5)
    F[p*(J+1L)+1L, , t] <- 1
    G[, , t] <- diag(d)
    G[p*(J+1L)+1L, p*(J+1L)+1L, t] <- .8
    G[p*(J+1L)+1L, p*(J+1L)+1L+seq_len(m), t] <- X[t, ]
  }
  settings <- covariate_direct_settings(list(direct_regression = list(enabled = TRUE,
    feature_names = "ppt", prior_variance = .7, discount = .98)))
  model <- list(m0 = seq_len(d)/10, C0 = diag(.4, d), FF = F, GG = G)
  D <- diag(.04, d)
  list(model = model, X = X, Xf = Xf, settings = settings, D = D, p = p, J = J,
    extension = univar_quantile_direct_extend(model, X, Xf, X[, "ppt", drop = FALSE],
      Xf[, "ppt", drop = FALSE], settings, p,
      source_names = if (J) c("glofas", "nwm")[seq_len(J)] else character(),
      discount_matrix = D, discount_matrix_k = D*3,
      lambda = .8, k = 3L, forecast_rule = "historical_discount"))
}

testthat::test_that("disabled direct extension returns the exact legacy structures", {
  z <- u_direct_fixture()
  out <- univar_quantile_direct_extend(z$model, NULL, NULL, NULL, NULL,
    list(enabled = FALSE), z$p, discount_matrix = z$D,
    discount_matrix_k = z$D*3, lambda = .8)
  testthat::expect_identical(out$model, z$model)
  testthat::expect_identical(out$discount_matrix, z$D)
  testthat::expect_null(out$metadata)
})

testthat::test_that("direct states are common once and transfer timing is preserved", {
  for (J in c(0L, 2L)) {
    z <- u_direct_fixture(J)
    out <- z$extension; meta <- out$metadata; spec <- meta$state_spec
    testthat::expect_equal(spec$state_dim, 2L*(J+1L)+1L+1L+2L)
    testthat::expect_length(spec$idx_beta, 1L)
    testthat::expect_equal(unname(lengths(spec$idx_delta)), rep(2L, J))
    for (t in seq_len(15L)) {
      testthat::expect_equal(out$model$FF[spec$idx_beta, , t], rep(unname(z$X[t, "ppt"]), J+1L))
      testthat::expect_equal(out$model$GG[spec$idx_zeta, spec$idx_psi, t], unname(z$X[t, ]))
      testthat::expect_equal(out$model$GG[spec$idx_beta, spec$idx_beta, t], 1)
    }
    for (h in seq_len(4L)) {
      testthat::expect_equal(meta$FF_future[spec$idx_beta, , h], rep(unname(z$Xf[h, "ppt"]), J+1L))
      testthat::expect_equal(meta$GG_future[spec$idx_zeta, spec$idx_psi, h], unname(z$Xf[h, ]))
    }
    testthat::expect_equal(out$model$C0[spec$idx_beta, spec$idx_beta], .7)
    testthat::expect_equal(out$discount_matrix[spec$idx_beta, spec$idx_beta], (1-.98)/.98)
  }
})

testthat::test_that("future locations and uncertainty use complete daily loadings", {
  z <- u_direct_fixture(); out <- z$extension; meta <- out$metadata; spec <- meta$state_spec
  d <- spec$state_dim; m <- rep(0, d); m[spec$idx_beta] <- 2
  C <- diag(.2, d); C[spec$idx_beta, spec$idx_zeta] <- .08
  C[spec$idx_zeta, spec$idx_beta] <- .08
  moments <- univar_quantile_direct_forecast_moments(meta, m, C)
  testthat::expect_equal(moments$location, unname(2*z$Xf[, "ppt"]))
  for (h in seq_len(4L)) {
    G <- meta$GG_future[, , h]; F <- meta$FF_future[, 1L, h]
    P <- G %*% C %*% t(G); C <- P + meta$discount_matrix*P
    testthat::expect_equal(moments$location_variance[h], drop(t(F)%*%C%*%F), tolerance = 1e-12)
  }
  testthat::expect_error(univar_quantile_direct_forecast_moments(meta, m[-1], C), "Invalid joint")
})

testthat::test_that("direct and transfer impulse effects retain the specified timing", {
  z <- u_direct_fixture(); meta <- z$extension$metadata; spec <- meta$state_spec
  for (h in seq_len(4L)) {
    meta$GG_future[spec$idx_zeta, spec$idx_psi, h] <- c(as.numeric(h == 1L), 0)
    meta$FF_future[spec$idx_beta, , h] <- as.numeric(h == 1L)
  }
  m <- rep(0, spec$state_dim); m[spec$idx_beta] <- .3; m[spec$idx_psi[1L]] <- .5
  out <- univar_quantile_direct_forecast_moments(meta, m, diag(.1, spec$state_dim))
  testthat::expect_equal(out$location, c(.8, .5*.8, .5*.8^2, .5*.8^3))
})

testthat::test_that("U forecast innovation laws are explicit and distinguishable", {
  z <- u_direct_fixture(); meta <- z$extension$metadata; d <- meta$state_spec$state_dim
  testthat::expect_error(univar_quantile_direct_extend(z$model, z$X, z$Xf,
    z$X[, "ppt", drop = FALSE], z$Xf[, "ppt", drop = FALSE], z$settings,
    z$p, discount_matrix = z$D, discount_matrix_k = z$D*3, lambda = .8),
    "explicit forecast rule")
  C <- diag(.3, d); m <- rep(0, d)
  discounted <- univar_quantile_direct_forecast_moments(meta, m, C)
  meta$forecast_rule <- "legacy_endpoint_anchor"
  anchored <- univar_quantile_direct_forecast_moments(meta, m, C)
  for (h in seq_len(4L)) {
    G <- meta$GG_future[, , h]
    testthat::expect_equal(anchored$innovation_covariance[, , h], G%*%C%*%t(G))
  }
  testthat::expect_true(all(anchored$location_variance > discounted$location_variance))
})

testthat::test_that("forward location draws retain joint covariance", {
  z <- u_direct_fixture(); meta <- z$extension$metadata; d <- meta$state_spec$state_dim
  C <- diag(.3, d); C[1,3] <- C[3,1] <- .12
  m <- seq_len(d)/20
  set.seed(530)
  endpoints <- m + t(chol(C)) %*% matrix(rnorm(d*16000L), d, 16000L)
  draws <- univar_quantile_direct_forecast_draws(meta, endpoints, m, C)
  moments <- univar_quantile_direct_forecast_moments(meta, m, C)
  testthat::expect_equal(colMeans(draws), moments$location, tolerance = .04)
  testthat::expect_equal(apply(draws, 2, var), moments$location_variance, tolerance = .05)
})

testthat::test_that("native augmented-state factor matches a dense joint Gaussian reference", {
  testthat::skip_if_not_installed("Rcpp")
  testthat::skip_if_not_installed("RcppEigen")
  testthat::skip_if_not_installed("RcppArmadillo")
  source(file.path(root_u_direct, "R/model_audit/quantile_native_v3.R"), local = TRUE)
  native <- new.env(parent = globalenv())
  Rcpp::sourceCpp(file.path(root_u_direct, "kalman.cpp"), env = native,
    cacheDir = file.path(tempdir(), "u_direct_native"), showOutput = FALSE)
  z <- u_direct_fixture(); out <- z$extension; model <- out$model
  d <- length(model$m0); Tn <- dim(model$FF)[3L]
  y <- matrix(sin(seq_len(Tn)/3), 1L); V <- array(.7, c(1L,1L,Tn))
  fit <- native$update_theta_cpp(model$GG, model$m0, model$C0, matrix(0,1L,Tn),
    V, model$FF, y, out$discount_matrix, out$discount_matrix_k,
    matrix(1,d,d), z$p, 0L, 3L, Tn, 3L, 1L)
  # Freeze exactly the discount innovations used by this pass. The independent
  # law then assembles a single dense precision matrix, with no Kalman recursion.
  seq <- list(m0 = model$m0, C0 = model$C0,
    H = c(list(matrix(0,0,d)), lapply(seq_len(Tn), function(t) t(model$FF[, , t, drop = FALSE][,1L,1L]))),
    G = c(list(NULL), lapply(seq_len(Tn), function(t) model$GG[, , t])),
    Q = c(list(NULL), lapply(seq_len(Tn), function(t) {
      prev <- if (t == 1L) model$C0 else fit$fC[, , t-1L]
      P <- model$GG[, , t] %*% prev %*% t(model$GG[, , t])
      out$discount_matrix*P
    })),
    R = c(list(matrix(numeric(),0,0)), lapply(seq_len(Tn), function(t) matrix(.7,1,1))),
    y = c(list(numeric()), lapply(seq_len(Tn), function(t) y[,t])))
  dense <- qnative_dense(seq)
  testthat::expect_equal(fit$sm, do.call(cbind, dense$means[-1L]), tolerance = 1e-7)
  for (t in seq_len(Tn)) testthat::expect_equal(fit$sC[, , t], dense$covs[[t+1L]], tolerance = 1e-7)
  testthat::expect_equal(drop(fit$sm0), dense$means[[1L]], tolerance = 1e-7)
  testthat::expect_error(native$update_theta_cpp(model$GG, model$m0[-1], model$C0,
    matrix(0,1L,Tn), V, model$FF, y, out$discount_matrix,
    out$discount_matrix_k, matrix(1,d,d), z$p, 0L, 3L, Tn, 3L, 1L), "inconsistent state")
})

testthat::test_that("regression-only theory diagnostic cannot be mistaken for U transfer extension", {
  env <- new.env(parent = globalenv())
  source(file.path(root_u_direct, "R/unified/families/exdqlm_univar/03_updates_vb_or_fitloop.R"), local = env)
  testthat::expect_error(env$univar_theory_run_cavi(list(),
    list(direct_regression = list(enabled = TRUE))), "has no transfer state")
})

testthat::test_that("actual U post rebuild uses saved daily loadings without old state globals", {
  testthat::skip_if_not_installed("exdqlm")
  source(file.path(root_u_direct, "R/model_audit/quantile_reference.R"), local = TRUE)
  e <- new.env(parent = baseenv())
  model_audit_extract_functions(file.path(root_u_direct, "R/environmetrics/30_univariate_and_misc.R"),
    c("univar_theory_post_prob", "univar_legacy_post_bundle_info", "univar_legacy_post_rebuild_outputs"), e)
  z <- u_direct_fixture(); meta <- z$extension$metadata; d <- meta$state_spec$state_dim
  e$TT <- 15L; e$ranges <- c(4L, 2L); e$n.samp <- 8L
  e$OUT_DIR <- tempfile("direct_u_post_"); dir.create(e$OUT_DIR)
  e$post_cache_path <- function(name) file.path(e$OUT_DIR, name)
  e$profile_section <- function(label, expr) expr
  e$post_transform_latent_log1p_cap <- function(x, ...) x
  e$post_quantile_curve_from_sample_cube <- function(sample_cube, ...) apply(sample_cube, c(1L,3L), mean)
  e$post_quantile_curve_crossing_summary <- function(...) list(per_time = data.frame(ok = TRUE), summary = data.frame(ok = TRUE))
  e$post_exdqlm_synthesize_from_sample_cube <- function(sample_cube, q_probs, n_samp, ...) {
    list(draws = matrix(0, n_samp, dim(sample_cube)[3L]),
      empirical_quantiles = matrix(0, length(q_probs), dim(sample_cube)[3L]),
      anchor_quantiles = matrix(0, length(q_probs), dim(sample_cube)[3L]))
  }
  e$sort_keep_na <- function(x) sort(x, na.last = TRUE)
  e$write.csv <- utils::write.csv
  sm <- matrix(0, d, e$TT); sm[meta$state_spec$idx_beta, ] <- 2
  sC <- array(0, c(d,d,e$TT)); theta <- array(rep(sm, e$n.samp), c(d,e$TT,e$n.samp))
  for (tag in c("25", "75")) {
    suffix <- paste0(tag, "_exAL_synth_DISC_uni")
    assign(paste0("samp.theta_", suffix), theta, e)
    assign(paste0("samp.sigma_", suffix), matrix(.5,1,e$n.samp), e)
    assign(paste0("samp.gamma_", suffix), matrix(0,1,e$n.samp), e)
    assign(paste0("new.theta.out_", suffix), list(sm = sm, sC = sC, covariate_state = meta), e)
  }
  old_root <- Sys.getenv("CALIBRATION_CODE_ROOT", unset = NA_character_)
  on.exit(if (is.na(old_root)) Sys.unsetenv("CALIBRATION_CODE_ROOT") else Sys.setenv(CALIBRATION_CODE_ROOT = old_root), add = TRUE)
  Sys.setenv(CALIBRATION_CODE_ROOT = root_u_direct)
  result <- e$univar_legacy_post_rebuild_outputs(c("25", "75"), days_hist_uni = 3L)
  testthat::expect_equal(result$xb_forecast[1L,1L,], unname(2*z$Xf[,"ppt"]))
  testthat::expect_equal(result$xb_hist_uni[1L,1L,], unname(2*tail(z$X[,"ppt"],3L)))
  testthat::expect_true(all(is.finite(result$y_forecast)))
  testthat::expect_false(any(c("GG", "FF", "X_f", "px", "ppx", "initial_delta") %in% ls(e)))
  bad <- get("new.theta.out_75_exAL_synth_DISC_uni", e)
  bad$covariate_state$forecast_rule <- "legacy_endpoint_anchor"
  assign("new.theta.out_75_exAL_synth_DISC_uni", bad, e)
  testthat::expect_error(e$univar_legacy_post_rebuild_outputs(c("25", "75")), "aligned saved")
})

testthat::test_that("actual U setup accepts independent explicit direct and transfer feature subsets", {
  source(file.path(root_u_direct,"R/model_audit/quantile_source_contracts.R"),local=TRUE)
  parsed<-parse(file.path(root_u_direct,"OptimalModelSLexAL.r"),keep.source=FALSE)
  setup<-qsrc_one(qsrc_find(parsed,function(x)is.call(x) && identical(x[[1L]],as.name("if")) &&
    identical(x[[2L]],quote(isTRUE(univ_direct_settings$enabled))) &&
    any(vapply(as.list(x[[3L]]),function(statement)qsrc_assignment(statement,"direct_extension"),FALSE))),"U direct setup")
  e<-new.env(parent=globalenv());e$p<-2L;e$J<-0L;e$TT<-4L;e$k<-3L;e$lambda<-.8;e$use_covariates<-TRUE
  e$X<-cbind(SOIL=c(.2,.4,.7,.5));e$X_f<-cbind(SOIL=c(.1,.8))
  e$X_direct_hist<-cbind(PPT=c(1.2,-.3,.5,.9));e$X_direct_future<-cbind(PPT=c(-.2,1.4))
  e$univ_direct_settings<-covariate_direct_settings(list(direct_regression=list(enabled=TRUE,
    feature_names="PPT",prior_variance=.7,discount=.98)))
  F<-array(rep(c(1,.5,1,0),e$TT),c(4L,1L,e$TT));G<-array(rep(diag(4L),e$TT),c(4L,4L,e$TT))
  G[3L,3L,]<-.8;G[3L,4L,]<-e$X[,1L]
  e$model<-list(m0=rep(0,4L),C0=diag(.3,4L),FF=F,GG=G)
  e$ex.df.mat<-diag(.01,4L);e$ex.df.mat.k<-diag(.03,4L)
  old<-Sys.getenv("DIRECT_REGRESSION_U_FORECAST_RULE",unset=NA_character_)
  on.exit(if(is.na(old))Sys.unsetenv("DIRECT_REGRESSION_U_FORECAST_RULE")else Sys.setenv(DIRECT_REGRESSION_U_FORECAST_RULE=old),add=TRUE)
  Sys.setenv(DIRECT_REGRESSION_U_FORECAST_RULE="historical_discount")
  eval(setup,e)
  spec<-e$univ_covariate_state$state_spec
  testthat::expect_identical(spec$direct_names,"PPT")
  testthat::expect_identical(spec$transfer_names,"SOIL")
  testthat::expect_equal(as.numeric(e$model$FF[spec$idx_beta,1L,]),unname(e$X_direct_hist[,1L]))
  testthat::expect_equal(as.numeric(e$univ_covariate_state$FF_future[spec$idx_beta,1L,]),unname(e$X_direct_future[,1L]))
  testthat::expect_equal(as.numeric(e$model$GG[spec$idx_zeta,spec$idx_psi,]),unname(e$X[,1L]))
})
