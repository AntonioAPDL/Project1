# Instrumentation/CLI contracts only. The central runner owns all execution.
root <- normalizePath(Sys.getenv("QUANTILE_OPTIMIZATION_SOURCE_ROOT",getwd()),mustWork=TRUE)
source(file.path(root,"R/model_audit/quantile_optimization_components.R"))

testthat::test_that("component runner refuses implicit roots and unknown scope", {
  testthat::expect_error(qoc_parse(character()))
  testthat::expect_error(qoc_parse(c("--output-dir","/tmp/unused")))
  testthat::expect_error(qoc_parse(c("--source-root",root,"--output-dir","/tmp/unused","--fit","TRUE")))
  testthat::expect_error(qoc_parse(c("--source-root",root,"--output-dir","/tmp/unused","--phase","w2")))
  testthat::expect_error(qoc_parse(c("--source-root",root,"--output-dir","/tmp/unused","--phase","w1","--phase","all")))
})

testthat::test_that("lexical extraction never executes the existing runner body", {
  path <- tempfile(fileext=".R")
  writeLines(c('stop("top-level sentinel")','fixture <- function() 3L'),path)
  on.exit(unlink(path))
  fn <- qoc_top_function(path,"fixture",new.env(parent=baseenv()))
  testthat::expect_identical(fn(),3L)
  writeLines('outer <- function() { fixture <- function() 3L }',path)
  testthat::expect_error(qoc_top_function(path,"fixture",new.env(parent=baseenv())))
})

testthat::test_that("count wrappers retain dynamic dependencies and RNG exactly", {
  a <- qoc_environment(root); b <- qoc_environment(root); counts <- qoc_instrument(b)
  set.seed(791); before <- .Random.seed
  expected <- a$qsc_constants(.2,c(-.1,0,.1))
  actual <- b$qsc_constants(.2,c(-.1,0,.1))
  testthat::expect_identical(actual,expected)
  testthat::expect_identical(.Random.seed,before)
  testthat::expect_identical(counts$counts()$qsc_constants,1L)
  counts$reset(); testthat::expect_identical(counts$counts()$qsc_constants,0L)
  # The closed IG branch exercises the explicit non-base setNames import.
  testthat::expect_equal(a$qsc_gig_centered(-6,4,0)$powers,c(`-1`=3,`1`=.4,`2`=.2))
})

testthat::test_that("sampler prefix is deterministic and excludes the IG draw branch", {
  e <- qoc_environment(root); setup <- qoc_sampler_setup(e)
  set.seed(792); before <- .Random.seed
  a <- setup(64L,-75.2,80,20); b <- setup(64L,-75.2,80,20)
  testthat::expect_identical(a,b)
  testthat::expect_identical(.Random.seed,before)
  testthat::expect_error(setup(64L,-6,4,0))
  testthat::expect_identical(.Random.seed,before)
})
