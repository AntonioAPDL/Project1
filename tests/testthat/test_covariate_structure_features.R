root <- normalizePath(testthat::test_path("..",".."))
source(file.path(root,"R/calibration/input_contract.R"))

testthat::test_that("four structures separate interaction and antecedent inclusion", {
  history <- data.frame(date=as.character(as.Date('1993-01-01')+0:4),
    ppt_mm=c(1,2,3,4,5),soil_m3_m3=c(.1,.2,.3,.4,.5))
  forecast <- data.frame(date=as.character(as.Date('1993-01-05')+1:3),
    ppt_mm=c(6,7,8),soil_m3_m3=c(.6,.7,.8))
  carry <- data.frame(date=c('1992-12-29','1992-12-30','1992-12-31'),ppt_mm=c(9,12,15))
  make <- function(recipe,scaling='none',future=forecast)calibration_build_features(
    history,future,'1993-01-05',recipe=recipe,precip_transform='log1p',
    history_start='1993-01-01',history_end='1993-01-05',horizon=3L,scaling=scaling,
    initial_lag=if(grepl('antecedent',recipe))'carry_in'else NULL,
    carry_in=if(grepl('antecedent',recipe))carry else NULL)
  base <- make('ppt_soil'); lag <- make('ppt_soil_antecedent')
  interaction <- make('ppt_soil_interaction'); both <- make('ppt_soil_antecedent_interaction')
  testthat::expect_identical(ncol(base$X_history),2L)
  testthat::expect_identical(ncol(lag$X_history),3L)
  testthat::expect_identical(ncol(interaction$X_history),3L)
  testthat::expect_identical(ncol(both$X_history),4L)
  testthat::expect_equal(unname(interaction$raw_history[,'PPT_x_SOIL']),log1p(1:5)*history$soil_m3_m3)
  testthat::expect_equal(unname(lag$raw_history[1,'PPT_antecedent3']),log1p(12))
  testthat::expect_equal(unname(lag$raw_future[1,'PPT_antecedent3']),log1p(mean(3:5)))
  testthat::expect_equal(unname(lag$raw_future[2,'PPT_antecedent3']),log1p(mean(4:6)))
  testthat::expect_identical(both$raw_history[,1:3],lag$raw_history)
  testthat::expect_identical(both$raw_history[,'PPT_x_SOIL'],interaction$raw_history[,'PPT_x_SOIL'])
  changed <- forecast;changed$ppt_mm[3]<-10000
  old <- make('ppt_soil_antecedent_interaction','zscore')
  new <- make('ppt_soil_antecedent_interaction','zscore',changed)
  testthat::expect_identical(old$X_history,new$X_history)
  testthat::expect_identical(old$X_future[1:2,],new$X_future[1:2,])
  testthat::expect_identical(old$feature_spec$center,new$feature_spec$center)
  testthat::expect_equal(unname(colMeans(old$X_history)),rep(0,4),tolerance=1e-14)
})
