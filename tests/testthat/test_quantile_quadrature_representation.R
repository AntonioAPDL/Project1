# A value-equal frame can serialize differently when R's growable-vector flag
# differs. The complete-factor identity contract includes those serialized
# bytes. Exercise the actual candidate and preserved original builder bodies,
# without any quadrature, distribution calculation, driver or fitted model.
root <- normalizePath(Sys.getenv("QUANTILE_OPTIMIZATION_SOURCE_ROOT", getwd()), mustWork = TRUE)
source_tree <- parse(file.path(root, "R/model_audit/quantile_structured_candidate.R"))
owner <- Filter(function(x) is.call(x) && length(x) == 3L &&
  identical(x[[1L]], as.name("<-")) && identical(x[[2L]], as.name("qsc_update")),
  as.list(source_tree))
stopifnot(length(owner) == 1L)
update_body <- owner[[1L]][[3L]][[3L]]
collect_calls <- function(x, predicate) {
  if (!is.call(x)) return(list())
  result <- if (predicate(x)) list(x) else list()
  for (child in as.list(x)[-1L]) result <- c(result, collect_calls(child, predicate))
  result
}
column_ifs <- collect_calls(update_body, function(x)
  identical(x[[1L]], as.name("if")) && identical(x[[2L]], as.name("use_columns")))
stopifnot(length(column_ifs) == 3L)
initialization <- column_ifs[[1L]][[3L]]
candidate_row <- column_ifs[[2L]][[3L]]
original_row <- column_ifs[[2L]][[4L]]
candidate_frame <- column_ifs[[3L]][[3L]]
original_frame <- column_ifs[[3L]][[4L]]
order_loop <- Filter(function(x) is.call(x) && identical(x[[1L]], as.name("for")) &&
  identical(x[[2L]], as.name("ii")), as.list(update_body)[-1L])
stopifnot(length(order_loop) == 1L)
order_body <- as.list(order_loop[[1L]][[4L]])[-1L]
assigns_grid_field <- function(x, field) is.call(x) && length(x) == 3L &&
  identical(x[[1L]], as.name("<-")) && is.call(x[[2L]]) &&
  identical(x[[2L]][[1L]], as.name("$")) && identical(x[[2L]][[2L]], as.name("grid")) &&
  identical(x[[2L]][[3L]], as.name(field))
first_derived <- which(vapply(order_body, assigns_grid_field, logical(1L), field = "log_weight"))
last_derived <- which(vapply(order_body, assigns_grid_field, logical(1L), field = "weight"))
stopifnot(length(first_derived) == 1L, length(last_derived) == 1L, first_derived < last_derived)
# This includes the exact actual `$<-.data.frame` expressions and their anchor,
# mass and logZ calculations. Replacing them with `[[<-` changes representation.
derived_operations <- order_body[seq.int(first_derived, last_derived)]

build_representation <- function(n, candidate) {
  e <- new.env(parent = baseenv())
  e$node_capacity <- as.integer(n); e$rows <- list(); e$use_columns <- candidate
  if (candidate) eval(initialization, e)
  e$gamma <- seq(-.2, .2, length.out = n)
  e$weight <- rep(1 / n, n)
  e$branch <- list(branch = "negative"); e$j <- 1L
  for (k in seq_len(n)) {
    e$k <- k
    e$t <- list(nu = -3.2, chi = 2.1, psi = .3, A = .4, B = 2.3,
      D = .2, cross = .1, log_c = -k / 9, log_prior_gamma = -.7)
    e$gig <- list(log_mass = -k / 11, E_sigma = .8, E_inv_sigma = 1.4,
      E_sigma2 = .9, E_log_sigma = -.3, entropy = .2, backend = "scaled_bessel",
      algebra_entropy = .2, entropy_identity_error = 0,
      entropy_identity_relative_error = 0, used_fallback = FALSE,
      numerical_error = 1e-12, bessel_logmass = -k / 11,
      logmass_crosscheck_error = 0, active_logmass_crosscheck_error = 0,
      fallback_reason = "")
    eval(if (candidate) candidate_row else original_row, e)
  }
  e$grid <- eval(if (candidate) candidate_frame else original_frame, e)
  for (operation in derived_operations) eval(operation, e)
  e$grid
}

testthat::test_that("typed buffers retain original serialized growth representation", {
  for (n in c(4L, 19L, 20L, 21L, 48L)) {
    original <- build_representation(n, FALSE)
    candidate <- build_representation(n, TRUE)
    context <- paste("node count", n)
    testthat::expect_true(identical(candidate, original, num.eq = FALSE,
      single.NA = FALSE, attrib.as.set = FALSE), info = context)
    testthat::expect_identical(serialize(candidate, NULL, version = 2L),
      serialize(original, NULL, version = 2L), info = context)
    testthat::expect_identical(lapply(candidate, serialize, connection = NULL, version = 2L),
      lapply(original, serialize, connection = NULL, version = 2L), info = context)
    testthat::expect_identical(names(candidate), names(original), info = context)
    testthat::expect_identical(vapply(candidate, typeof, character(1L)),
      vapply(original, typeof, character(1L)), info = context)
    testthat::expect_identical(.row_names_info(candidate, 0L), .row_names_info(original, 0L),
      info = context)
  }
})
