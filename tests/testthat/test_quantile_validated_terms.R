# Q1b changes only repeated validation of canonical frozen node statistics.
# The reference below removes that one private selector from the actual update;
# public terms, geometry and the full original formulas remain source-owned.
q1b_root <- normalizePath(Sys.getenv("QUANTILE_OPTIMIZATION_SOURCE_ROOT", getwd()), mustWork = TRUE)
source(file.path(q1b_root, "R/model_audit/quantile_optimization_components.R"), local = TRUE)
q1b_tree <- parse(file.path(q1b_root, "R/model_audit/quantile_structured_candidate.R"), keep.source = FALSE)
q1b_function <- function(name) {
  found <- Filter(function(x) is.call(x) && length(x) == 3L &&
    identical(x[[1L]], as.name("<-")) && identical(x[[2L]], as.name(name)), as.list(q1b_tree))
  stopifnot(length(found) == 1L)
  found[[1L]][[3L]]
}
q1b_assigns <- function(x, name) is.call(x) && length(x) == 3L &&
  identical(x[[1L]], as.name("<-")) && identical(x[[2L]], as.name(name))
q1b_public <- q1b_function("qsc_terms")
q1b_update <- q1b_function("qsc_update")
q1b_nodes <- as.list(q1b_update[[3L]])[-1L]
q1b_selection <- which(vapply(q1b_nodes, function(x) is.call(x) &&
  identical(x[[1L]], as.name("if")) && identical(x[[2L]], as.name("plain_grid")), logical(1L)))
stopifnot(length(q1b_selection) == 1L)
q1b_selected <- as.list(q1b_nodes[[q1b_selection]][[3L]])[-1L]
q1b_private_assignment <- Filter(function(x) q1b_assigns(x, "terms_validated"), q1b_selected)
stopifnot(length(q1b_private_assignment) == 1L)
q1b_private <- q1b_private_assignment[[1L]][[3L]]
q1b_reference <- q1b_update
q1b_reference[[3L]] <- as.call(c(list(as.name("{")), q1b_nodes[-q1b_selection]))

q1b_environment <- function(reference = FALSE) {
  e <- qoc_environment(q1b_root)
  if (reference) e$qsc_update <- eval(q1b_reference, e)
  e
}
q1b_statistics <- function(e, f) {
  take <- seq_len(f$nn)
  e$qsc_make_stats(f$y, f$exps[take], f$exps2[take] - f$exps[take]^2,
    f$uts, f$inv.uts, f$sts, f$sts2)
}
q1b_error <- function(expr) tryCatch({force(expr); NA_character_}, error = conditionMessage)

q1b_run <- function(reference = FALSE, style = "plain") {
  e <- q1b_environment(reference)
  f <- qoc_fixture(q1b_root, e, .2)
  statistics <- q1b_statistics(e, f)
  p0 <- f$p0; aa <- f$prior_s[1L]; bb <- f$prior_s[2L]
  if (style == "named_stat") statistics$N <- stats::setNames(statistics$N, "augmented_count")
  if (style == "attributed_stat") attr(statistics$sum_v, "audit_attribute") <- "accepted_scalar"
  if (style == "classed_stats") class(statistics) <- c("audit_classed_statistics", "list")
  if (style == "named_prior") {
    aa <- stats::setNames(aa, "shape"); bb <- stats::setNames(bb, "scale")
  }
  if (style == "attributed_p0") attr(p0, "audit_attribute") <- "accepted_scalar"
  prior <- e$qfe_gamma_prior(f$prior_g, f$prior_bounds)
  counts <- new.env(parent = emptyenv())
  counts$validation <- 0L; counts$terms <- 0L; counts$gammas <- numeric()
  e$qsc_validate_stats <- local({fn <- e$qsc_validate_stats; ct <- counts
    function(stats) {ct$validation <- ct$validation + 1L; fn(stats)}
  })
  e$qsc_terms <- local({fn <- e$qsc_terms; ct <- counts
    function(gamma, stats, p0, a_sigma, b_sigma, log_prior_gamma) {
      ct$terms <- ct$terms + 1L
      fn(gamma, stats, p0, a_sigma, b_sigma, log_prior_gamma)
    }
  })
  callback <- function(g) {
    counts$gammas <- c(counts$gammas, g)
    prior$log_density(g)
  }
  # One minimal order deliberately returns an unresolved component factor.
  # There is no adapter, fit, posterior-accuracy or convergence assertion here.
  value <- e$qsc_update(statistics, p0, aa, bb, callback,
    integration_support = f$bounds, prior_support = f$prior_bounds,
    orders = 2L, tolerance = f$tolerance)
  list(value = value, validation = counts$validation, terms = counts$terms, gammas = counts$gammas)
}

testthat::test_that("Q1b_ast_private_terms_exact_public_tail", {
  public_body <- as.list(q1b_public[[3L]])
  testthat::expect_identical(public_body[[2L]], quote(stats <- qsc_validate_stats(stats)))
  public_tail <- as.call(c(list(as.name("{")), public_body[-c(1L, 2L)]))
  testthat::expect_identical(q1b_private[[2L]], q1b_public[[2L]])
  testthat::expect_identical(q1b_private[[3L]], public_tail)
  geometry <- which(vapply(q1b_nodes, q1b_assigns, logical(1L), name = "geometry"))
  eligibility <- which(vapply(q1b_nodes, q1b_assigns, logical(1L), name = "plain_grid"))
  testthat::expect_true(length(geometry) == 1L && length(eligibility) == 1L &&
    geometry < eligibility && eligibility < q1b_selection)
  testthat::expect_length(q1b_selected, 2L)
  expected_selector <- parse(text = paste0("term_at <- function(g) ",
    "terms_validated(g, stats, p0, a_sigma, b_sigma, log_prior_gamma)"), keep.source = FALSE)[[1L]]
  testthat::expect_identical(q1b_selected[[2L]], expected_selector)
})

testthat::test_that("Q1b_public_validation_error_order", {
  e <- q1b_environment()
  invalid_stats <- list(N = NA_real_)
  testthat::expect_identical(q1b_error(e$qsc_terms(stop("gamma forced"), invalid_stats,
    stop("p0 forced"), stop("shape forced"), stop("scale forced"), stop("prior forced"))),
    "Malformed original-v sufficient statistics.")
  f <- qoc_fixture(q1b_root, e, .2); statistics <- q1b_statistics(e, f)
  testthat::expect_identical(q1b_error(e$qsc_terms(NA_real_, statistics, f$p0,
    stop("shape forced"), stop("scale forced"), stop("prior forced"))),
    "Invalid structured-coordinate parameters.")
  testthat::expect_identical(q1b_error(e$qsc_terms(.1, statistics, f$p0, 0,
    stop("scale forced"), stop("prior forced"))), "Invalid structured-coordinate parameters.")
})

testthat::test_that("Q1b_update_parameter_error_order", {
  e <- q1b_environment()
  testthat::expect_identical(q1b_error(e$qsc_update(list(N = NA_real_), stop("p0 forced"),
    stop("shape forced"), stop("scale forced"), stop("prior forced"))),
    "Malformed original-v sufficient statistics.")
  f <- qoc_fixture(q1b_root, e, .2); statistics <- q1b_statistics(e, f)
  testthat::expect_identical(q1b_error(e$qsc_update(statistics, f$p0, 0,
    stop("scale forced"), stop("prior forced"), integration_support = f$bounds,
    prior_support = f$prior_bounds, orders = 2L)), "Invalid structured-coordinate parameters.")
})

testthat::test_that("Q1b_canonical_node_counts_and_callback_order", {
  original <- q1b_run(reference = TRUE)
  candidate <- q1b_run()
  nodes <- sum(candidate$value$diagnostics$nodes)
  testthat::expect_gt(nodes, 0)
  testthat::expect_identical(serialize(candidate$value, NULL, version = 2L),
    serialize(original$value, NULL, version = 2L))
  testthat::expect_equal(original$validation - candidate$validation, nodes)
  testthat::expect_equal(original$terms - candidate$terms, nodes)
  testthat::expect_identical(candidate$gammas, original$gammas)
  testthat::expect_equal(length(candidate$gammas), original$terms)
  testthat::expect_identical(candidate$validation, candidate$terms + 1L)
  testthat::expect_identical(original$validation, original$terms + 1L)
})

testthat::test_that("Q1b_noncanonical_public_path", {
  for (style in c("named_stat", "attributed_stat", "classed_stats", "named_prior", "attributed_p0")) {
    original <- q1b_run(reference = TRUE, style = style)
    candidate <- q1b_run(style = style)
    testthat::expect_identical(serialize(candidate$value, NULL, version = 2L),
      serialize(original$value, NULL, version = 2L), info = style)
    testthat::expect_identical(candidate$validation, original$validation, info = style)
    testthat::expect_identical(candidate$terms, original$terms, info = style)
    testthat::expect_identical(candidate$gammas, original$gammas, info = style)
  }
})
