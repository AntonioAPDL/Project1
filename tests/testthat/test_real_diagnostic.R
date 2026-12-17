library(testthat)
source(file.path(normalizePath(testthat::test_path("..", "..")), "R/calibration/real_diagnostic.R"))

campaign_fixture <- function() list(kind="approved_bounded_real_diagnostic_v1",
  diagnostic_only_archive_use_approved=TRUE, structured_exact_candidate_approved=TRUE,
  source_adopted=FALSE, calibration_agreed=FALSE, reference_replacement=FALSE,
  full_history_fitting=FALSE, history_start="2010-01-01", origin="2021-01-23",
  history_rows=4041, max_iter=150, n_draws=256, feature_recipe="ppt_soil",
  lambda=.97, discount=.9999, c=1, epsilon=365)

test_that("explicit diagnostic permission does not adopt sources or calibration", {
  x <- campaign_fixture(); expect_silent(qd_validate_campaign(x))
  for (key in c("source_adopted","calibration_agreed","reference_replacement","full_history_fitting")) {
    changed <- x; changed[[key]] <- TRUE
    expect_error(qd_validate_campaign(changed), "Unsupported diagnostic scope")
  }
  for (key in c("diagnostic_only_archive_use_approved","structured_exact_candidate_approved")) {
    changed <- x; changed[[key]] <- FALSE
    expect_error(qd_validate_campaign(changed), "Explicit diagnostic approvals")
  }
})
test_that("the diagnostic approval cannot silently expand dates, controls or effort", {
  x <- campaign_fixture()
  for (pair in list(list("history_start","1993-01-01"),list("origin","2022-12-25"),
    list("max_iter",1000),list("n_draws",2000),list("history_rows",48),list("lambda",.99))) {
    changed <- x; changed[[pair[[1]]]] <- pair[[2]]
    expect_error(qd_validate_campaign(changed))
  }
})
test_that("actual diagnostic evidence cannot be changed after binding", {
  path <- tempfile(); writeLines("actual bounded input", path); ref <- qd_ref(path)
  expect_identical(qd_checked(ref), normalizePath(path))
  writeLines("changed", path); expect_error(qd_checked(ref), "Diagnostic reference changed")
})
test_that("iteration diagnostic extensions require a distinct bounded approval", {
  x<-campaign_fixture();x$max_iter<-300
  expect_error(qd_validate_campaign(x),"limits differ")
  x$kind<-"approved_quantile_iteration_diagnostic_v2"
  expect_error(qd_validate_campaign(x),"Explicit iteration diagnostic")
  x$iteration_observability_approved<-TRUE;x$one_sweep_witness_approved<-TRUE
  expect_silent(qd_validate_campaign(x))
  x$max_iter<-301;expect_error(qd_validate_campaign(x),"limits differ")
})
test_that("extracted checkpoint sampler preserves the established predictive RNG sequence", {
  owner<-new.env(parent=globalenv())
  sys.source(file.path(normalizePath(testthat::test_path("..","..")),
    "R/calibration/precalibration_producer.R"),owner)
  sys.source(file.path(normalizePath(testthat::test_path("..","..")),
    "R/calibration/real_diagnostic.R"),owner)
  owner$shared_quantile_location_draws<-function(result,n_draws,seed){
    set.seed(seed);matrix(runif(n_draws*28),n_draws,28)}
  fit<-list(probability=.05,variant="exAL-U-T1",capture=list(
    new.gamsig.out=list(factors=list("fixture"))),owner=list(e=list(
      qfe_draw=function(factor,n)list(sigma=runif(n,.8,1.2),gamma=rep(0,n)))))
  old<-owner$pc_quantile_predict(fit)
  new<-owner$qd_predict_capture(fit$capture,fit$owner,fit$variant,fit$probability,64L)
  expect_identical(new,old$forecast_log1p)
  expect_identical(.Random.seed,old$rng_after)
})

test_that("targeted extension cannot expand routes or silently change the older cap", {
  x<-campaign_fixture();x$kind<-"approved_quantile_cap_extension_v3"
  x$max_iter<-600;x$iteration_observability_approved<-TRUE;x$one_sweep_witness_approved<-TRUE
  x$expansion_authorized<-FALSE;x$route_caps<-list("exAL-U-T1"=400,"exAL-M-T1"=600)
  x$jobs<-lapply(names(x$route_caps),function(v)list(id=paste0(v,".q05"),variant=v,probability=.05))
  expect_silent(qd_validate_campaign(x))
  bad<-x;bad$route_caps[[1]]<-600;expect_error(qd_validate_campaign(bad),"two declared")
  bad<-x;bad$jobs[[1]]$probability<-.2;expect_error(qd_validate_campaign(bad),"two declared")
  bad<-x;bad$expansion_authorized<-TRUE;expect_error(qd_validate_campaign(bad),"two declared")
  bad<-x;bad$kind<-"approved_quantile_iteration_diagnostic_v2"
  expect_error(qd_validate_campaign(bad),"limits differ")
})
