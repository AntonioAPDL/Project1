# Numerical backend selection only: the GIG law, sufficient statistics,
# priors, support and outer quadrature tolerance are unchanged.
qgab_root <- normalizePath(testthat::test_path("..", ".."))
qgab <- new.env(parent = globalenv())
for (f in c("quantile_stable_moments.R", "quantile_structured_candidate.R",
  "quantile_factor_engine.R")) sys.source(file.path(qgab_root, "R/model_audit", f), qgab)

testthat::test_that("the optional absolute budget refuses malformed precision controls", {
  for (budget in list(0, -1, NA_real_, NaN, Inf, c(1e-7, 1e-8), numeric(), "1e-7"))
    testthat::expect_error(qgab$qsc_gig(-3, 2, .4,
      absolute_crosscheck_tolerance = budget), "positive finite")
})

testthat::test_that("well-conditioned and inverse-gamma results retain their previous arithmetic", {
  for (parameters in list(c(-3.5, 7, 0), c(-2.5, 3, .7), c(1.5, 2, .4))) {
    legacy <- do.call(qgab$qsc_gig, as.list(parameters))
    checked <- do.call(qgab$qsc_gig, c(as.list(parameters),
      list(absolute_crosscheck_tolerance = 1e-7)))
    testthat::expect_identical(checked, legacy)
  }
  ig <- qgab$qsc_gig(-3.5, 7, 0, absolute_crosscheck_tolerance = 1e-7)
  testthat::expect_identical(ig$backend, "exact_inverse_gamma")
  testthat::expect_equal(ig$E_sigma, 3.5/2.5)
  testthat::expect_equal(ig$E_inv_sigma, 1)
})

testthat::test_that("large-log-mass Bessel disagreement selects the existing centered law", {
  # Actual tail node from the preserved N=1476 synthetic GloFAS coordinate.
  args <- list(nu = -2216.0000000001, chi = 774782863.61984599,
    psi = 442892372.11234576)
  legacy <- do.call(qgab$qsc_gig, args)
  checked <- do.call(qgab$qsc_gig, c(args, list(absolute_crosscheck_tolerance = 1e-7)))
  centered <- do.call(qgab$qsc_gig_centered, c(args, list(powers = c(-1, 1, 2))))
  testthat::expect_identical(legacy$backend, "scaled_bessel_with_centered_logmoment")
  testthat::expect_gt(legacy$active_logmass_crosscheck_error, 1e-7)
  testthat::expect_lte(legacy$active_logmass_crosscheck_error, legacy$crosscheck_tolerance)
  testthat::expect_identical(checked$fallback_reason, "bessel_centered_absolute_logmass_budget")
  testthat::expect_identical(checked$backend, "centered_log_sigma_integral")
  testthat::expect_identical(checked$log_mass, centered$log_mass)
  testthat::expect_identical(checked$active_logmass_crosscheck_error, 0)
  testthat::expect_identical(checked$E_sigma, unname(centered$powers["1"]))
  testthat::expect_identical(checked$E_inv_sigma, unname(centered$powers["-1"]))
  testthat::expect_identical(checked$E_sigma2, unname(centered$powers["2"]))
  testthat::expect_lt(checked$numerical_error, 1e-7)
})

testthat::test_that("the original failed forecast coordinate passes the unchanged strict outer gate", {
  # Frozen seven sufficient statistics from the first complete-data exAL-M-T0
  # update, source GloFAS: 48 historical rows plus 28*51 issued member rows.
  # Original diagnostic SHA256:
  # 38dc6853c455fa784272962ca633413cc7ac62e417a9911b4a247d905e7ca25d
  stats <- list(N = 1476, sum_r2_inv = 1769.7864026485536,
    sum_r = 300.35571360353322, sum_v = 5621.0894065636385,
    sum_sr_inv = 439.79960679483821, sum_s = 1181.7189796926389,
    sum_s2_inv = 2716.2825036374015)
  support <- c(-1.0876409206842648, 1.0876409206842648)
  prior <- qgab$qfe_gamma_prior(c(0, 1e10, 1), support)
  factor <- qgab$qsc_update(stats, .5, 2.0000000001, 1.0000000001,
    prior$log_density, integration_support = support, prior_support = support,
    orders = c(8L, 16L, 32L), tolerance = 1e-7)
  testthat::expect_true(factor$converged)
  testthat::expect_identical(factor$status, "converged")
  testthat::expect_equal(factor$diagnostics$order, c(8L, 16L, 32L))
  testthat::expect_lte(factor$refinement_error, 1e-7)
  testthat::expect_lte(max(factor$grid$gig_error), 1e-7)
  testthat::expect_lte(max(factor$grid$active_logmass_crosscheck_error), 1e-7)
  testthat::expect_true(any(factor$grid$gig_fallback_reason == "bessel_centered_absolute_logmass_budget"))
  testthat::expect_equal(sum(factor$grid$normalized_weight), 1, tolerance = 1e-10)
  testthat::expect_true(all(factor$grid$quadrature_weight > 0))
  testthat::expect_identical(nrow(factor$grid), 704L)
  testthat::expect_identical(factor$prior_support, support)
  testthat::expect_identical(factor$integration_support, support)
  # The former 128-order result had already converged global moments; only
  # the inconsistent selected-backend crosscheck prevented its acceptance.
  reference <- c(E.sigma = 2.588600900841767, E.inv.sigma = .38648339681831001,
    E.gam = .012062017567151024, E.c2.invb.absgam2.sigma = .00044662028140881601,
    E.c.invb.absgam = .0030745576070552107, E.c.a.invb.absgam = -.00027061675346615871,
    E.a2.invb.inv.sigma = .00016405354690424051, E.invb.inv.sigma = .048300176919208432,
    E.a.invb.inv.sigma = -.0018670673854539583, E.log.sig.b = 3.0305456762484875,
    E.log.sig = .95089191946586105, E.log.B = 2.0796537567826263,
    E.prior.sig.gam = -4.0163173935757648, E.log.prior.sigma = -3.239159155191909,
    E.log.prior.gamma = -.777158238383856, V.gam = .00018468479375073374,
    V.sigma = .0030252523320832836)
  actual <- unlist(factor$moments)
  testthat::expect_identical(names(actual), names(reference))
  testthat::expect_lt(max(abs(actual-reference)/pmax(1, abs(actual), abs(reference))), 1e-7)
  testthat::expect_lt(abs(factor$log_normalizer - -5863.5918074315532), 1e-7)
  testthat::expect_true(is.finite(qgab$qsc_as_legacy(factor)$E.sigma))
})
