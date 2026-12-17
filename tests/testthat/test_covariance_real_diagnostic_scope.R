library(testthat)
root<-normalizePath(test_path("..",".."))
source(file.path(root,"R/calibration/real_diagnostic.R"))

test_that("covariance real diagnostics cannot expand or promote their scope", {
  x<-list(kind="approved_quantile_covariance_diagnostic_v4",expansion_authorized=FALSE,
    max_iter=600,route_caps=list(`AL-M-T0`=400,`exAL-M-T1`=600),
    jobs=list(list(id="AL-M-T0.q50",variant="AL-M-T0",probability=.5),
      list(id="exAL-M-T1.q95",variant="exAL-M-T1",probability=.95)),
    spatial_handoff=qd_ref(file.path(root,"config/glofas_spatial_input_preparation.json")),
    iteration_observability_approved=TRUE,one_sweep_witness_approved=TRUE,
    diagnostic_only_archive_use_approved=TRUE,structured_exact_candidate_approved=TRUE,
    source_adopted=FALSE,calibration_agreed=FALSE,reference_replacement=FALSE,full_history_fitting=FALSE,
    history_start="2010-01-01",origin="2021-01-23",history_rows=4041,n_draws=256,
    feature_recipe="ppt_soil",lambda=.97,discount=.9999,c=1,epsilon=365)
  expect_invisible(qd_validate_campaign(x))
  for(key in c("source_adopted","calibration_agreed","reference_replacement","full_history_fitting")) {
    y<-x;y[[key]]<-TRUE;expect_error(qd_validate_campaign(y),"Unsupported")
  }
  y<-x;y$jobs[[2]]$probability<-.05
  expect_error(qd_validate_campaign(y),"Only the two")
  y<-x;y$jobs[[1]]$variant<-"N-M-T0"
  expect_error(qd_validate_campaign(y),"Only the two")
  y<-x;y$history_start<-"1993-01-01"
  expect_error(qd_validate_campaign(y),"calendar")
  y<-x;y$epsilon<-1
  expect_error(qd_validate_campaign(y),"constants")
  y<-x;y$spatial_handoff$sha256<-paste(rep("0",64),collapse="")
  expect_error(qd_validate_campaign(y),"reference changed")
  expect_error(qd_covariance_guard(4041,list(configuration=list(kind="old"))),"campaign")
})
