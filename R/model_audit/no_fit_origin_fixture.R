# Deterministic scalar-weather fixture; never a scientific source qualification.
qoi_fixture <- function(repo_root, missing = TRUE) {
  f <- shared_model_fixture(48L, missing = missing)
  spec <- shared_mean_weather_v3_specification()
  physical <- shared_inputs_v2_weather(f$weather_members, as.Date(f$view$origin))$physical_means
  days <- f$weather_members[f$weather_members$member == 0L, setdiff(names(f$weather_members), "member")]
  days$precip_mm <- physical$ppt_mm; days$soil_m3_m3 <- physical$soil_m3_m3
  days$precip_numerical_bound_mm <- .01; days$soil_numerical_bound_m3_m3 <- .001
  days$time_contract <- spec$time_contract; days <- days[, spec$daily_columns]
  native <- expand.grid(day = 1:28, endpoint = 1:4, variable = c("SOILW", "APCP"),
    role = c("provider_perturbed_mean", "control"), stringsAsFactors = FALSE)
  native$target_date <- as.character(as.Date(f$view$origin) + native$day)
  native$lead_hours <- 24L * (native$day + 1L) + 6L * native$endpoint
  native$native_perturbed_count <- 30L
  native$message_sha256 <- vapply(seq_len(nrow(native)), function(i)
    digest::digest(paste("fixture", i), algo = "sha256"), "")
  hash <- function(x) digest::digest(paste("synthetic-only", x), algo = "sha256")
  summary <- list(kind = spec$kind, schema_version = spec$schema_version, definition = spec$definition,
    precision = list(kind = spec$precision_kind, bound_reference = spec$bound_reference,
      rule_sha256 = hash("precision"), assumptions = "Synthetic fixture precision only"),
    provenance = list(source_inventory_sha256 = hash("inventory"), native_qualification_sha256 = hash("qualification"),
      fixed_point_sha256 = hash("point"), native_fields = native[, spec$native_columns]), days = days)
  view <- shared_inputs_prepare_mean_v3(f$history, summary, f$view$origin,
    recipe = "ppt_soil", history_start = f$history$date[1L], synthetic_fixture = TRUE)
  list(view = view, products = shared_inputs_attach_products_v2(view, f$nwm_members, f$glofas_members),
    direct_settings = list(enabled = TRUE, feature_names = c("PPT", "SOIL"), prior_variance = .7, discount = .9999),
    fixture_assets = list(history = f$history, weather = summary, nwm = f$nwm_members, glofas = f$glofas_members),
    fixture_controls_selected_for_study = FALSE)
}

# Check the actual pure Gaussian builders and the actual quantile direct-state
# extensions. No filtering, likelihood, VB update or forecast draw is invoked.
qoi_matrix_checks <- function(bundle, repo_root) {
  qoi_require(isTRUE(bundle$view$synthetic_fixture), "Matrix probe is synthetic only")
  g <- shared_gaussian_owner(repo_root)
  for (name in c("ndlm_exact_fit", "ndlm_univar_run_closed_form", "ndlm_exact_hist_forward_pass",
    "ndlm_exact_state_sequence_smoother", "ndlm_univar_draw_state_t"))
    g[[name]] <- function(...) stop("Inference is forbidden in the no-fit constructor probe", call. = FALSE)
  q <- new.env(parent = baseenv())
  q$tail <- utils::tail; q$head <- utils::head
  for (file in c("R/unified/covariate_state_spec.R", "R/unified/univar_quantile_direct.R",
    "R/unified/families/exdqlm_multivar_direct.R")) sys.source(file.path(repo_root, file), q)
  controls <- shared_gaussian_fixture_controls(max_iter = 1L, n_draws = 4L)
  results <- list(); base_F <- c(1, 1, 0, 1, 0, 1, 0)
  same <- function(a, b) isTRUE(all.equal(unname(a), unname(b), tolerance = 1e-12, check.attributes = TRUE))
  for (variant in names(bundle$view$routes)) {
    inputs <- shared_model_inputs(bundle$view, bundle$products, variant, bundle$direct_settings, repo_root)
    univar <- grepl("-U-T1$", variant); keep <- !grepl("-M-T0$", variant)
    gaussian_id <- sub("^(AL|exAL)-", "N-", variant)
    built <- shared_gaussian_environment(repo_root, function() {
      cst <- shared_gaussian_constants(g, gaussian_id, bundle$direct_settings, controls)
      list(constants = cst, model = if (univar) g$ndlm_univar_build_model_sequences(inputs, cst)
        else g$ndlm_exact_build_registry(inputs, cst))
    })
    model <- built$model; X <- inputs$X; Xf <- inputs$X_future; TT <- nrow(X)
    spec <- model$state_specification$history
    if (univar) {
      qoi_require(same(model$F_hist[, spec$idx_beta, drop = FALSE], X) &&
        same(model$F_future[, spec$idx_beta, drop = FALSE], Xf), "Gaussian U direct loadings differ")
      qoi_require(all(model$G_hist[spec$idx_zeta, spec$idx_zeta, ] == controls$lambda), "U persistence differs")
      for (t in seq_len(TT)) qoi_require(same(model$G_hist[spec$idx_zeta, spec$idx_psi, t], X[t, ]), "U transfer row differs")
      if (!startsWith(variant, "N-")) {
        legacy_c <- built$constants; legacy_c$direct_regression <- list(enabled = FALSE)
        legacy <- g$ndlm_univar_build_legacy_model_sequences(inputs, legacy_c)
        d <- length(legacy$m0)
        native <- list(FF = array(t(legacy$F_hist), c(d, 1L, TT)), GG = legacy$G_hist,
          m0 = legacy$m0, C0 = legacy$C0_star)
        aug <- q$univar_quantile_direct_extend(native, X, Xf, X, Xf, bundle$direct_settings,
          7L, discount_matrix = legacy$discount_mat, discount_matrix_k = legacy$discount_mat,
          lambda = controls$lambda, forecast_rule = "historical_discount")
        qoi_require(same(t(matrix(aug$model$FF, spec$state_dim, TT)), model$F_hist) &&
          same(aug$model$GG, model$G_hist) && same(aug$metadata$GG_future, model$G_future),
          "Quantile U constructor differs from independent Gaussian layout")
      }
      results[[variant]] <- list(variant = variant, status = "PASS_PURE_MATRIX_CONSTRUCTORS",
        history_dim = spec$state_dim, future_dims = rep(spec$state_dim, 28L), direct_dim = length(spec$idx_beta),
        transfer_future_active = TRUE, recursive_rule_configured = !startsWith(variant, "N-"))
    } else {
      qoi_require(same(model$hist_obs_by_time$usgs[, spec$idx_beta, drop = FALSE], X), "M historical direct row differs")
      for (k in 1:28) {
        s <- model$lead_specs[[k]]
        qoi_require(same(s$h_usgs[s$idx_beta], Xf[k, ]) && (length(s$idx_transfer) > 0L) == keep,
          "M future direct/transfer semantics differ")
      }
      if (!startsWith(variant, "N-")) {
        # Independent legacy native order: theta, discrepancies, transfer.
        J <- 2L; p <- 7L; ppx <- ncol(X) + 1L; d <- p * (J + 1L) + ppx
        FF <- array(0, c(d, 3L, TT)); GG <- array(0, c(d, d, TT))
        for (t in seq_len(TT)) {
          GG[, , t] <- diag(d)
          for (j in 0:J) GG[p * j + seq_len(p), p * j + seq_len(p), t] <- model$G_base
          z <- p * (J + 1L) + 1L; GG[z, z, t] <- controls$lambda; GG[z, z + seq_len(ncol(X)), t] <- X[t, ]
          FF[seq_len(p), , t] <- base_F
          FF[z, , t] <- 1
          for (j in 1:J) FF[p * j + seq_len(p), j + 1L, t] <- base_F
        }
        Gf <- Ff <- vector("list", 2L); ranges <- c(28L, 8L); lengths <- c(8L, 20L); start <- 1L
        for (seg in 1:2) {
          ns <- 3L - seg; dim_f <- p * (ns + 1L) + if (keep) ppx else 0L
          Gf[[seg]] <- array(0, c(dim_f, dim_f, lengths[seg])); Ff[[seg]] <- matrix(0, dim_f, ns)
          Ff[[seg]][seq_len(p), ] <- base_F
          for (j in seq_len(ns)) Ff[[seg]][p * j + seq_len(p), j] <- base_F
          if (keep) Ff[[seg]][p * (ns + 1L) + 1L, ] <- 1
          for (h in seq_len(lengths[seg])) {
            Gf[[seg]][, , h] <- diag(dim_f)
            for (j in 0:ns) Gf[[seg]][p * j + seq_len(p), p * j + seq_len(p), h] <- model$G_base
            if (keep) { z <- p * (ns + 1L) + 1L; Gf[[seg]][z, z, h] <- controls$lambda
              Gf[[seg]][z, z + seq_len(ncol(X)), h] <- Xf[start + h - 1L, ] }
          }
          start <- start + lengths[seg]
        }
        nf <- if (keep) d else d - ppx; df <- diag(.01, d)
        aug <- q$disc_direct_extend_multivar(list(FF = FF, GG = GG, m0 = rep(0, d), C0 = diag(d)),
          df, df, array(rep(diag(.01, nf), 2L), c(nf, nf, 2L)),
          array(rep(diag(.01, nf), 2L), c(nf, nf, 2L)), Gf, Ff,
          list(history = X, future = Xf, transfer_history = X, source_names = c("glofas", "nws")),
          bundle$direct_settings, p, J, ppx, ranges, 10L, keep)
        perm <- aug$metadata$canonical_from_native
        for (t in seq_len(TT)) {
          qoi_require(same(aug$model$GG[perm, perm, t], model$hist_G_list[[t]]), "M native transition constructor differs")
          for (j in 1:3) qoi_require(same(aug$model$FF[perm, j, t], model$hist_obs_by_time[[j]][t, ]), "M native loading differs")
        }
        qoi_require(isTRUE(aug$metadata$transfer_forecast_active) == keep, "M transfer policy differs")
        start <- 1L
        for (seg in 1:2) {
          names_f <- aug$metadata$forecast_state_names[[seg]]
          for (h in seq_len(lengths[seg])) {
            for (j in seq_len(dim(aug$forecast_F[[seg]])[2L]))
              qoi_require(same(aug$forecast_F[[seg]][1:2, j, h], Xf[start + h - 1L, ]),
                "M native future direct coefficients differ")
            qoi_require(same(aug$forecast_G[[seg]][1:2, 1:2, h], diag(2L)), "M direct identity transition differs")
            if (keep) qoi_require(same(aug$forecast_G[[seg]][match("zeta", names_f),
              match(paste0("psi:", colnames(Xf)), names_f), h], Xf[start + h - 1L, ]),
              "M native future transfer covariates differ")
          }
          start <- start + lengths[seg]
        }
      }
      results[[variant]] <- list(variant = variant, status = "PASS_PURE_MATRIX_CONSTRUCTORS",
        history_dim = spec$state_dim, future_dims = as.integer(model$state_dim_by_lead$state_dim),
        direct_dim = length(spec$idx_beta), transfer_future_active = keep)
    }
  }
  list(kind = "synthetic_no_fit_actual_matrix_constructor_checks_v1", rows = results,
    fitting_authorized = FALSE, model_fits_started = 0L, historical_states = 48L,
    observation_loading_and_evolution_checked = TRUE, inference_accuracy_assessed = FALSE,
    source_identities = c(lapply(attr(g, "source_refs"), function(x) qoi_identity(x$path)),
      lapply(c("R/calibration/shared_gaussian_consumer.R", "R/unified/covariate_state_spec.R",
        "R/unified/univar_quantile_direct.R", "R/unified/families/exdqlm_multivar_direct.R"),
        function(x) qoi_identity(file.path(repo_root, x)))))
}
