library(testthat)
workflow <- normalizePath(if (file.exists("scripts/build_emos_nwm_multimodel.R")) "." else "../..")
source(file.path(workflow, "scripts/build_emos_nwm_multimodel.R"), local = TRUE)
emos_load_sources(workflow, environment())
settings <- jsonlite::fromJSON(file.path(workflow, "config/emos_nwm_multimodel_20261208.json"))

test_that("source loading is inert and preserves the original TN implementation", {
  p <- seq_len(20000) / 20001
  for (mu in c(-20, -.5, 0, 2)) {
    q <- c2_qtnorm(p, mu, .7)
    score <- nrf_sorted_scores(q, 1.2)$legacy
    expect_equal(score, c2_tn_crps(1.2, mu, .7), tolerance = 2e-4)
    expect_true(all(is.finite(q)) && all(q >= 0) && all(diff(q) >= 0))
  }
})

test_that("products use separate mean and variance predictors with nested single-product models", {
  m <- matrix(c(.2, .3, 2, 3), 2, 2); v <- matrix(c(.1, .2, .01, .02), 2, 2)
  theta <- c(.1, .5, log(.2), 2)
  single <- emos_parameters(theta, m[, 2, drop = FALSE], v[, 2, drop = FALSE])
  nested <- emos_parameters(emos_nested_start(theta, "N"), m, v)
  expect_equal(single, nested, tolerance = 1e-15)
  expect_equal(nested$mu, .1 + .5 * m[, 2])
  expect_equal(nested$sigma^2, .2 + 2 * v[, 2])
})

test_that("feature qualification rejects duplicates, family errors and wrong member counts", {
  x <- data.frame(issue_date = "2022-01-01", target_date = "2022-01-02", lead_day = 1,
    product_family = "NWM-2.1", ensemble_mean = .5, ensemble_variance = .2, n_members = 7L)
  expect_equal(emos_validate_features(x, "N", settings)$member_count, 7L)
  expect_error(emos_validate_features(rbind(x, x), "N", settings), "Duplicate")
  bad <- x; bad$product_family <- "NWM-2.0"
  expect_error(emos_validate_features(bad, "N", settings), "family")
  bad <- x; bad$n_members <- 6L
  expect_error(emos_validate_features(bad, "N", settings), "moments")
  bad <- x; bad$target_date <- "2022-01-03"
  expect_error(emos_validate_features(bad, "N", settings), "dates")
})

test_that("training is matured, version matched and joined on exact forecast pairs", {
  issue <- as.character(seq.Date(as.Date("2021-04-01"), as.Date("2021-12-22"), by = "day"))
  feature <- function(product) data.frame(issue_date = issue,
    target_date = as.character(as.Date(issue) + 8), lead_day = 8L,
    product_family = emos_family(issue, product, settings), ensemble_mean = seq_along(issue) / 100,
    ensemble_variance = .1, member_count = if (product == "G") 51L else 7L)
  n <- feature("N"); g <- feature("G")
  history <- data.frame(date = as.character(seq.Date(as.Date("2021-01-01"), as.Date("2021-12-21"), by = "day")), Y = 1)
  n <- emos_validate_features(n, "N", settings); g <- emos_validate_features(g, "G", settings)
  single <- emos_training(history, n, g, "2021-12-21", 8L, settings)
  joint <- emos_training(history, n, g, "2021-12-21", 8L, settings, TRUE)
  expect_equal(min(single$issue_date), "2021-04-20")
  expect_equal(min(joint$issue_date), "2021-05-26")
  expect_equal(max(joint$issue_date), "2021-12-13")
  expect_true(all(joint$target_date <= "2021-12-21"))
  g <- g[g$issue_date != "2021-06-01", ]
  reduced <- emos_training(history, n, g, "2021-12-21", 8L, settings, TRUE)
  expect_equal(nrow(reduced), nrow(joint) - 1L)
  expect_false("2021-06-01" %in% reduced$issue_date)
  history <- rbind(history, data.frame(date = "2021-12-22", Y = 1e9))
  expect_error(emos_training(history, n, g, "2021-12-21", 8L, settings), "future")
})

test_that("a future verification perturbation cannot enter a training design", {
  issue <- as.character(seq.Date(as.Date("2021-01-01"), as.Date("2022-01-02"), by = "day"))
  feature <- data.frame(issue_date = issue, target_date = as.character(as.Date(issue) + 1), lead_day = 1L,
    product_family = emos_family(issue, "N", settings), ensemble_mean = .2, ensemble_variance = .1, member_count = 7L)
  history <- data.frame(date = as.character(seq.Date(as.Date("2021-01-01"), as.Date("2022-01-03"), by = "day")), Y = .8)
  before <- emos_training(history[history$date <= "2022-01-01", ], feature, feature, "2022-01-01", 1L, settings)
  history$Y[history$date > "2022-01-01"] <- 1e20
  after <- emos_training(history[history$date <= "2022-01-01", ], feature, feature, "2022-01-01", 1L, settings)
  expect_identical(before, after)
})

test_that("generic optimization has valid nested solutions and no RNG side effect", {
  n <- 150L; idx <- seq_len(n)
  train <- data.frame(observed = pmax(.02, .2 + .7 * (1 + sin(idx / 9)) + .15 * cos(idx / 3)),
    m_N = 1 + sin(idx / 9), v_N = .1 + .02 * cos(idx / 7),
    m_G = .7 + .4 * cos(idx / 11), v_G = .2 + .01 * sin(idx / 5))
  set.seed(34); before <- .Random.seed
  single <- emos_fit(train, settings)
  joint <- emos_fit(train, settings, TRUE, list(single_N = emos_nested_start(single$theta, "N")))
  expect_identical(before, .Random.seed)
  expect_true(joint$objective <= single$objective + 1e-7)
  expect_true(single$projected_gradient <= settings$projected_gradient_tolerance)
  expect_true(joint$projected_gradient <= settings$projected_gradient_tolerance)
  expect_true(all(joint$theta[c("b_G", "b_N", "d_G", "d_N")] >= 0))
  expect_true(exp(joint$theta[["log_c"]]) > 0)
  expect_error(emos_fit(train[1:10, ], settings), "insufficient")
})

test_that("new deterministic grids have the established score and event schemas", {
  values <- matrix(rep(c2_qtnorm(seq_len(2000) / 2001, 1, .5), 8), 2000, 8)
  truth <- data.frame(date = as.character(as.Date("2022-01-01") + seq_len(8)), Y = seq(.2, 1.6, length.out = 8))
  truth$discharge_cms <- expm1(truth$Y)
  result <- emos_cases("EMOS-NWM", "2022-01-01", values, truth, settings)
  expect_equal(nrow(result$scores_per_case), 16L)
  expect_equal(nrow(result$quantiles_per_case), 112L)
  expect_true(all(is.na(result$scores_per_case$iid_adjusted_crps)))
  expect_true(all(result$quantiles_per_case$hit_weak == result$quantiles_per_case$hit_strict + result$quantiles_per_case$is_exact_tie))
  expect_true(all(rowSums(result$intervals_per_case[c("lower_miss", "inside", "upper_miss")]) == 1))
  for (i in seq_len(8)) expect_equal(result$scores_per_case$original_grid_formula_score[[i]],
    nrf_sorted_scores(values[, i], truth$Y[[i]])$legacy, tolerance = 1e-14)
})

test_that("summary schemas and common-case skill reproduce current diagnostic conventions", {
  origins <- c("2022-01-01", "2022-02-01")
  values <- matrix(rep(c2_qtnorm(seq_len(2000) / 2001, 1, .5), 8), 2000, 8)
  truth <- data.frame(date = as.character(c(as.Date(origins[[1]]) + 1:8, as.Date(origins[[2]]) + 1:8)), Y = 1)
  truth$discharge_cms <- expm1(truth$Y)
  a <- lapply(origins, function(o) emos_cases("EMOS-NWM", o, values, truth, settings))
  bind <- function(name) nrf_bind(lapply(a, `[[`, name))
  reference <- bind("scores_per_case")
  summary <- emos_summaries(bind("scores_per_case"), bind("quantiles_per_case"), bind("intervals_per_case"), reference, origins)
  expect_true(all(summary$summary_pooled$ecdf_crpss == 0))
  expect_true(all(summary$summary_pooled$n_valid_cases == 16L))
  expect_true(all(summary$calibration_summary$n_expected == summary$calibration_summary$n_valid))
  expect_true(all(summary$interval_summary$n_expected == summary$interval_summary$n_valid))
  article <- "/data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3/artifacts/gaussian_refit_revision/diagnostics/results"
  if (dir.exists(article)) for (name in names(summary)) expect_identical(names(summary[[name]]), names(c2_read(file.path(article, paste0(name, ".csv")))))
})

test_that("portable snapshots reject traversal, repeated roles and tampered bytes", {
  bundle <- tempfile("emos-role-fixture-"); dir.create(bundle)
  on.exit(unlink(bundle, recursive = TRUE))
  payload <- file.path(bundle, "payload.txt"); writeLines("qualified fixture", payload)
  entries <- lapply(seq_len(16L), function(i) list(role = paste0("fixture_", i),
    snapshot_relpath = "payload.txt", sha256 = c2_hash(payload), bytes = unname(file.info(payload)$size)))
  manifest <- list(schema_version = 1L, sources = entries)
  c2_json(manifest, file.path(bundle, "source_manifest.json"))
  expect_length(emos_snapshot_sources(bundle), 16L)
  manifest$sources[[2L]]$role <- manifest$sources[[1L]]$role
  c2_json(manifest, file.path(bundle, "source_manifest.json"))
  expect_error(emos_snapshot_sources(bundle), "Duplicate")
  manifest$sources[[2L]]$role <- "fixture_2"; manifest$sources[[1L]]$snapshot_relpath <- "../outside.txt"
  c2_json(manifest, file.path(bundle, "source_manifest.json"))
  expect_error(emos_snapshot_sources(bundle), "Unsafe")
  manifest$sources[[1L]]$snapshot_relpath <- "payload.txt"
  c2_json(manifest, file.path(bundle, "source_manifest.json")); writeLines("modified fixture", payload)
  expect_error(emos_snapshot_sources(bundle), "hash or size")
})

test_that("relocated real snapshots qualify without original evidence paths and without fitting", {
  original <- "/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/emos_nwm_multimodel_20261208_r01/fits_r01"
  skip_if_not(file.exists(file.path(original, "acceptance.json")), "Optional bounded real-data portable qualification")
  relocated <- tempfile("emos-relocated-"); dir.create(relocated)
  on.exit(unlink(relocated, recursive = TRUE))
  manifest <- jsonlite::fromJSON(file.path(original, "source_manifest.json"), simplifyVector = FALSE)
  for (i in seq_along(manifest$sources)) {
    entry <- manifest$sources[[i]]; dest <- file.path(relocated, entry$snapshot_relpath)
    dir.create(dirname(dest), recursive = TRUE, showWarnings = FALSE)
    expect_true(file.copy(file.path(original, entry$snapshot_relpath), dest))
    manifest$sources[[i]]$source_path <- paste0("/unavailable-original-emos-inputs/", i)
  }
  qi <- which(vapply(manifest$sources, `[[`, character(1), "role") == "nwm_qualification")
  qpath <- file.path(relocated, manifest$sources[[qi]]$snapshot_relpath)
  qualification <- jsonlite::fromJSON(qpath, simplifyVector = FALSE)
  for (role in c("inputs_manifest", "preparation_config", "alignment_preflight"))
    qualification[[role]]$path <- paste0("/unavailable-original-emos-inputs/", role)
  c2_json(qualification, qpath)
  manifest$sources[[qi]]$sha256 <- c2_hash(qpath); manifest$sources[[qi]]$bytes <- unname(file.info(qpath)$size)
  c2_json(manifest, file.path(relocated, "source_manifest.json"))
  result <- NULL
  invisible(capture.output(result <- emos_build(workflow, replay_bundle = relocated, validate_only = TRUE)))
  expect_identical(result$status, "preflight_passed")
  expect_identical(result$eligible_fits, 80L)
  expect_identical(result$fits_started, 0L)
  expect_false(result$output_written)
  expect_false(dir.exists(file.path(relocated, "results")))
})
