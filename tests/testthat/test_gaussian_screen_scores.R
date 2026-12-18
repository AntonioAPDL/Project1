root <- normalizePath(testthat::test_path("..",".."))
source(file.path(root,"R/calibration/compact_outputs.R"))
source(file.path(root,"R/calibration/selection.R"))
source(file.path(root,"R/calibration/gaussian_screen_scores.R"))

testthat::test_that("CSV reasons keep their schema for complete and excluded windows", {
  file <- tempfile(tmpdir=root);on.exit(unlink(file))
  writeLines(c('target_date,observed_raw,eligible,exclusion_reason',
    '2021-01-24,1,TRUE,','2021-01-25,2,TRUE,'),file)
  obs <- gss_read_observations(file)
  testthat::expect_identical(obs$exclusion_reason,c('',''))
  testthat::expect_type(obs$observed_raw,'double')
  writeLines(c('target_date,observed_raw,eligible,exclusion_reason',
    '2021-01-24,1,TRUE,','2021-01-25,,FALSE,QUALITY'),file)
  obs <- gss_read_observations(file)
  testthat::expect_identical(obs$exclusion_reason,c('','QUALITY'))
  testthat::expect_true(is.na(obs$observed_raw[2]))
})

testthat::test_that("interval-form WIS has the correct seven-quantile normalization", {
  q <- matrix(c(0,0,.2,.4,.7,1.1,2,0,.1,.3,.5,1,2,4),7,2)
  y <- c(0,6)
  tab <- gss_intervals(q,y)
  expected <- vapply(1:2,function(j) {
    a<-tab[tab$target_index==j,]
    (.5*abs(y[j]-q[4,j])+sum((1-a$level)/2*a$interval_score))/3.5
  },0.0)
  testthat::expect_equal(expected,cco_wis(q,y),tolerance=1e-14)
  testthat::expect_equal(sort(unique(tab$level)),c(.3,.6,.9))
  testthat::expect_true(all(tab$width>=0))
})

testthat::test_that("paired gains retain exact origin matching and zero-reference NA", {
  x <- data.frame(candidate=rep(c('base','other'),each=2),origin=rep(c('a','b'),2),
    short=c(0,2,0,1),long=c(0,4,0,3),objective=c(0,3,0,2))
  p <- gss_paired(x,'base')
  testthat::expect_equal(p$absolute_gain,c(0,0,0,1))
  testthat::expect_true(all(is.na(p$relative_gain[c(1,3)])))
})

testthat::test_that("an origin-dependent nomination is visible without adding candidates", {
  x <- data.frame(candidate=rep(c('base','other'),each=3),origin=rep(c('a','b','c'),2),
    objective=c(10,10,10,1,11,11))
  summary <- data.frame(candidate=c('base','other'),eligible=TRUE,
    objective=c(10,23/3),complexity_rank=c(0L,1L))
  policy <- list(reference='base',practical_relative_gain=.02,numerical_tolerance_absolute=1e-10)
  loo <- gss_leave_one_out(x,summary,policy)
  testthat::expect_identical(loo$winner,c('base','other','other'))
  testthat::expect_equal(nrow(loo),3)
  testthat::expect_identical(gss_policy_choice(summary,policy)$winner,'other')
})
