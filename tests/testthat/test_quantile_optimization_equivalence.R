root <- normalizePath(Sys.getenv("QUANTILE_OPTIMIZATION_SOURCE_ROOT",getwd()),mustWork=TRUE)
source(file.path(root,"R/model_audit/quantile_optimization_components.R"))
source(file.path(root,"scripts/run_quantile_optimization_equivalence.R"))

testthat::test_that("pair CLI requires explicit bounded roots and known options", {
  testthat::expect_error(qop_parse(character()))
  testthat::expect_error(qop_parse(c("--baseline-root","","--candidate-root","b","--output-dir","c")))
  testthat::expect_error(qop_parse(c("--baseline-root",root,"--output-dir","/tmp/unused")))
  testthat::expect_error(qop_parse(c("--baseline-root",root,"--candidate-root",root,"--output-dir","/tmp/unused","--fit","TRUE")))
  x <- qop_parse(c("--baseline-root","a","--candidate-root","b","--output-dir","c"))
  testthat::expect_identical(x$phase,"correctness")
})

testthat::test_that("evidence sanitization retains finite values and explicit nulls", {
  x <- qop_finite_json(list(metric=c(1,Inf,-Inf,NaN),flag=TRUE,text="retained"))
  testthat::expect_identical(x$metric[1],1)
  testthat::expect_true(all(is.na(x$metric[-1])))
  testthat::expect_error(qop_finite_json(new.env()))
})

testthat::test_that("comparison distinguishes equal valid results from unequal RNG", {
  a <- qop_outcome(function() list(value=stats::runif(2)),9L)
  b <- qop_outcome(function() list(value=stats::runif(2)),9L)
  testthat::expect_true(all(unlist(qop_compare(a,b))))
  b$RNG_after[2] <- b$RNG_after[2]+1L
  testthat::expect_false(qop_compare(a,b)$RNG_after)
})

testthat::test_that("grid schema preserves integer panel and named row differences", {
  a <- data.frame(gamma=.1,branch="positive",panel=1L,gig_fallback=FALSE)
  b <- a;b$panel <- as.numeric(b$panel)
  testthat::expect_false(identical(qop_grid_schema(a),qop_grid_schema(b)))
  b <- a;rownames(b) <- "named_scalar"
  testthat::expect_false(identical(qop_grid_schema(a),qop_grid_schema(b)))
})

testthat::test_that("noncanonical grid columns cannot pass the plain contract", {
  partial <- data.frame(gamma=.1,branch="positive",panel=1L,gig_fallback=FALSE)
  testthat::expect_false(qop_grid_contract(partial))
})
