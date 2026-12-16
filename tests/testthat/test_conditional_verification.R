library(testthat)
source(file.path(normalizePath(testthat::test_path("..","..")),"R/calibration/conditional_verification.R"))
cv_fixture <- function(variant="A",origin="2021-04-23",excluded=integer()) {
  dates<-as.character(as.Date(origin)+1:28);eligible<-!1:28 %in% excluded
  obs<-data.frame(target_date=dates,observed_raw=ifelse(eligible,1,NA_real_),eligible=eligible,
    exclusion_reason=ifelse(eligible,"","excluded"))
  list(kind="calibration_masked_verification_v1",variant=variant,origin=origin,role="fixture",
    verification_case_sha256=paste(origin,paste(excluded,collapse=",")),observations=obs,
    cases=data.frame(origin=origin,lead=1:28,target_date=dates,eligible=eligible,exclusion_reason=obs$exclusion_reason),
    selection_performed=FALSE,scores=if(!any(eligible))NULL else list(per_target=data.frame(
      target_index=which(eligible),target_date=dates[eligible],wis_raw=as.numeric(which(eligible)),wis_log1p=as.numeric(which(eligible))/2),
      intervals=do.call(rbind,lapply(c(.8,.9),function(level)data.frame(target_index=which(eligible),
        target_date=dates[eligible],level=level,covered=which(eligible)%%2L==0L,
        width_raw=2,interval_score_raw=4))),
      quantile_coverage=do.call(rbind,lapply(c(.2,.5,.8),function(probability)data.frame(
        target_index=which(eligible),target_date=dates[eligible],probability=probability,
        quantile_raw=2,observed_below_or_equal=TRUE)))))
}
cv_tags <- function(origin="2021-04-23")calibration_calendar_conditions(origin,
  as.character(as.Date(origin)+1:28),c(11,12,1,2,3,4),"provisional_calendar_fixture")
test_that("known calendar transitions distinguish issue from target seasons",{
  tags<-cv_tags();expect_true(all(tags$issue_season=="wet"));expect_equal(sum(tags$target_season=="wet"),7)
  expect_error(calibration_calendar_conditions("2021-04-23",c("2021-04-23"),c(1,2),"x"),"calendar")
  expect_error(calibration_calendar_conditions("2021-04-23",as.character(as.Date("2021-04-23")+1:28),1:12,"x"),"season")
})
test_that("excluded leads stay excluded and sparse groups are descriptive",{
  records<-list(cv_fixture(excluded=c(2,9)),cv_fixture("B",excluded=c(2,9)))
  out<-calibration_conditional_report(records,cv_tags(),"fixture",minimum_origins=3)
  row<-subset(out$summary,variant=="A" & season=="wet" & lead_group=="1_8")
  expect_equal(row$eligible_cases,7);expect_equal(row$excluded_cases,1)
  expect_equal(row$mean_origin_WIS,mean((1:8)[-2]));expect_identical(row$status,"SPARSE_DESCRIPTIVE_GROUP")
  expect_false(out$selection_performed);expect_false(out$independence_assumed)
  expect_error(calibration_conditional_report(records,cv_tags(),"assessment",3),"role")
})
test_that("method-specific missingness and repeated records cannot ease a comparison",{
  a<-cv_fixture();b<-cv_fixture("B",excluded=2)
  expect_error(calibration_conditional_report(list(a,b),cv_tags(),"fixture",3),"identical cases")
  expect_error(calibration_conditional_report(list(a,a),cv_tags(),"fixture",3),"one verified")
})
test_that("empty verification stays unavailable rather than zero",{
  out<-calibration_conditional_report(list(cv_fixture(excluded=1:28)),cv_tags(),"fixture",3)
  row<-subset(out$summary,season=="wet" & lead_group=="1_8")
  expect_true(is.na(row$mean_origin_WIS));expect_identical(row$status,"NO_ELIGIBLE_CASES")
})

test_that("conditional interval and quantile summaries use origin means",{
  a<-cv_fixture();b<-cv_fixture(origin="2021-04-24",excluded=2:8)
  out<-calibration_conditional_report(list(a,b),rbind(cv_tags(),cv_tags("2021-04-24")),"fixture",3)
  row<-subset(out$summary,season=="wet" & lead_group=="1_8")
  expect_equal(row$mean_origin_WIS,(4.5+1)/2)
  expect_equal(row$mean_origin_WIS_log1p,(2.25+.5)/2)
  row<-subset(out$intervals,season=="wet" & lead_group=="1_8" & level==.8)
  expect_equal(row$mean_origin_covered,.25)
  expect_equal(row$mean_origin_width_raw,2)
  expect_equal(row$eligible_origins,2)
  row<-subset(out$quantiles,season=="wet" & lead_group=="1_8" & probability==.2)
  expect_equal(row$mean_origin_observed_below_or_equal,1)
  expect_equal(row$mean_origin_check_loss_raw,.8)
})
test_that("incomplete score grids and missing eligible scores are refused",{
  a<-cv_fixture();a$scores$intervals<-a$scores$intervals[-1,]
  expect_error(calibration_conditional_report(list(a),cv_tags(),"fixture",3),"Incomplete")
  a<-cv_fixture();a$scores<-NULL
  expect_error(calibration_conditional_report(list(a),cv_tags(),"fixture",3),"lack scores")
})
