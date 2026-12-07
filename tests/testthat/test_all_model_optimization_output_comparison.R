# Small comparison fixtures only. No model, native compilation or subprocess.
source(testthat::test_path("..", "..", "scripts", "check_all_model_optimization_outputs.R"))
amoc_test_pass <- function(rows) all(vapply(rows, function(x) identical(x$status, "pass"), FALSE))
amoc_test_capture <- function() {
  x <- setNames(rep(list(NULL), length(amoc_quantile_top())), amoc_quantile_top())
  x$TT <- 48L; x$TT_sub <- 48L; x$iter <- 4L; x$max_iter <- 4L
  x$new.theta.out <- list(sm = matrix(c(1, 2, 3, 4), 2L), sC = array(rep(diag(2L), 2L), c(2L, 2L, 2L)))
  x$new.gamsig.out <- list(factors = list(list(payload = list(moments = list(E.sigma = 1), entropy = 2), factor_id = "immutable-payload")))
  x[[".Random.seed"]] <- c(10403L, 1L, 2L)
  x$rng_kind <- c("Mersenne-Twister", "Inversion", "Rejection")
  x$native_rng_states <- list(exal = list(seed = 5, counter = 3), truncnorm = list(seed = 6, counter = 4))
  x$local_scope <- list(ranges = c(12L, 8L), num_mem = c(3L, 2L), y = c(1, 2),
    samp.gamma = matrix(0, 1L, 2L), samp.sigma = matrix(1, 1L, 2L),
    samp.sts = array(1, c(1L, 2L, 2L)), samp.uts = array(2, c(1L, 2L, 2L)), result = list(samp_theta = array(3, c(2L, 2L, 2L))))
  x$effective_environment <- list(UNIV_RETROS_CSV = "/fixture/retros.csv", UNIFIED_UNIV_RDATA_OUT = "/run/fit.RData", UNIV_GAMSIG_MAX_ITER = "4")
  x$effective_policy <- list(discount = .9999, support = c(-1, 1), source_hash = "same-mathematics")
  x
}

testthat::test_that("exact numeric comparison retains type dimension nonfinite patterns and errors", {
  a <- matrix(c(1, NA_real_, Inf, -Inf, NaN, 2), 2L)
  same <- amoc_compare(a, a)
  testthat::expect_true(amoc_test_pass(same))
  testthat::expect_identical(same[[1L]]$metrics$max_absolute_error, 0)
  b <- a; b[1L] <- 1 + 1e-12
  changed <- amoc_compare(a, b)
  testthat::expect_false(amoc_test_pass(changed))
  testthat::expect_gt(changed[[1L]]$metrics$max_absolute_error, 0)
  testthat::expect_false(amoc_test_pass(amoc_compare(1:3, as.numeric(1:3))))
  testthat::expect_false(amoc_test_pass(amoc_compare(matrix(1:4, 2L), array(1:4, c(2L, 2L, 1L)))))
  b <- a; b[3L] <- -Inf
  testthat::expect_false(amoc_test_pass(amoc_compare(a, b)))
})

testthat::test_that("classed payload fields attrs membership and scientific hashes are never dropped", {
  a <- list(state = structure(list(mean = c(1, 2)), class = c("scientific_factor", "list")), rng = list(before = 1:3, after = 4:6))
  testthat::expect_true(amoc_test_pass(amoc_compare(a, a)))
  b <- a; attr(b$state, "changed") <- TRUE
  testthat::expect_false(amoc_test_pass(amoc_compare(a, b)))
  b <- a; b$rng$after[1L] <- 100L
  testthat::expect_false(amoc_test_pass(amoc_compare(a, b)))
  b <- a; b$unexpected <- 3
  testthat::expect_false(amoc_test_pass(amoc_compare(a, b)))
  testthat::expect_false(amoc_test_pass(amoc_compare(list(source_hash = "before"), list(source_hash = "after"))))
})

testthat::test_that("only explicit path fields are rebased and NULL membership is preserved", {
  x <- list(UNIV_RETROS_CSV = "/a/retros.csv", QUANTILE_SYNTHETIC_MANIFEST = "/a/fixture_manifest.json", scientific_label = "/a/retros.csv", nothing = NULL)
  z <- amoc_rebase(x, c(FIXTURE = "/a"))
  testthat::expect_identical(z$UNIV_RETROS_CSV, "<FIXTURE>/retros.csv")
  testthat::expect_identical(z$QUANTILE_SYNTHETIC_MANIFEST, "<FIXTURE>/fixture_manifest.json")
  testthat::expect_identical(z$scientific_label, x$scientific_label)
  testthat::expect_identical(names(z), names(x))
  testthat::expect_null(z$nothing)
})

testthat::test_that("quantile sampled arrays RNG effective work and immutable factors are required", {
  a <- amoc_test_capture(); roots <- c(RUN = "/run", FIXTURE = "/fixture", SOURCE = "/source")
  same <- amoc_compare_quantile(a, a, roots, roots, "after_sampling")
  testthat::expect_true(amoc_test_pass(same))
  for (what in c("rng", "draw", "work", "factor", "missing", "extra")) {
    b <- a
    if (what == "rng") b$native_rng_states$exal$counter <- 99
    if (what == "draw") b$local_scope$samp.uts[1L] <- 3
    if (what == "work") b$effective_environment$UNIV_GAMSIG_MAX_ITER <- "5"
    if (what == "factor") b$new.gamsig.out$factors[[1L]]$payload$entropy <- 3
    if (what == "missing") b$local_scope$result <- NULL
    if (what == "extra") b$unclassified_capture <- 17
    testthat::expect_false(amoc_test_pass(amoc_compare_quantile(a, b, roots, roots, "after_sampling")), info = what)
  }
})

testthat::test_that("full versus compact claims only its declared retained scientific projection", {
  a <- amoc_test_capture(); a$local_scope$forensic_only <- c(7, 8)
  b <- a; b$local_scope$forensic_only <- NULL
  roots <- c(RUN = "/run", FIXTURE = "/fixture", SOURCE = "/source")
  limited <- amoc_compare_quantile(a, b, roots, roots, "after_sampling", "full", "compact")
  testthat::expect_true(amoc_test_pass(limited))
  declared <- Filter(function(row) grepl("declared_compact_scope", row$id, fixed = TRUE), limited)[[1L]]
  testthat::expect_identical(declared$metrics$baseline_full_only, list("forensic_only"))
  testthat::expect_false(amoc_test_pass(amoc_compare_quantile(a, b, roots, roots, "after_sampling", "full", "full")))
  b$local_scope$unknown_compact <- 10
  testthat::expect_false(amoc_test_pass(amoc_compare_quantile(a, b, roots, roots, "after_sampling", "full", "compact")))
})

testthat::test_that("source contracts validate bytes in each version without equating source hashes", {
  root <- tempfile("amoc_sources_"); dir.create(root); on.exit(unlink(root, recursive = TRUE), add = TRUE)
  file <- file.path(root, "component.R"); writeLines("x <- 1", file)
  contract <- list(component.R = amoc_hash(file))
  testthat::expect_true(amoc_source_check(root, contract))
  writeLines("x <- 2", file)
  testthat::expect_false(amoc_source_check(root, contract))
  testthat::expect_true(amoc_source_check(root, list(component.R = amoc_hash(file))))
  testthat::expect_false(amoc_source_check(root, list()))
  testthat::expect_false(amoc_source_check(root, setNames(list("anything"), "../component.R")))
})

testthat::test_that("external scientific source hashes take precedence over controller paths", {
  dependencies <- list(OptimalModelSLexAL.r = "controller-hash")
  dependencies[["/frozen/science/OptimalModelSLexAL.r"]] <- "actual-scientific-hash"
  dependencies[["/frozen/science/R/disc_w/05_save_state.R"]] <- "actual-helper-hash"
  dependencies[["/frozen/science/scripts/run_quantile_audit_integration.R"]] <- "instrumentation-hash"
  selected <- amoc_quantile_sources(dependencies, "/frozen/science")
  testthat::expect_identical(selected$scientific$OptimalModelSLexAL.r, "actual-scientific-hash")
  testthat::expect_identical(selected$scientific[["R/disc_w/05_save_state.R"]], "actual-helper-hash")
  testthat::expect_false("scripts/run_quantile_audit_integration.R" %in% names(selected$scientific))
  testthat::expect_identical(selected$ownership, "selected_absolute_scientific_root")
  old <- amoc_quantile_sources(list(OptimalModelSLexAL.r = "historical"), "/immutable/archive")
  testthat::expect_identical(old$scientific$OptimalModelSLexAL.r, "historical")
})
