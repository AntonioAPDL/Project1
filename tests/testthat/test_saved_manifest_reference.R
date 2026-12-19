root<-normalizePath(testthat::test_path('..','..'))
source(file.path(root,'R/calibration/first_gaussian_job.R'))
source(file.path(root,'R/calibration/gaussian_screen_closeout.R'))

testthat::test_that('file reference storage modes do not change exact identity', {
  a<-list(path='/explicit/fixture',bytes=123L,sha256=paste(rep('a',64),collapse=''))
  b<-a;b$bytes<-123
  testthat::expect_false(identical(a,b))
  testthat::expect_identical(gsc_canonical(a),gsc_canonical(b))
  for(key in names(a)) {
    changed<-b;changed[[key]]<-if(key=='bytes')124 else paste0(changed[[key]],'changed')
    testthat::expect_false(identical(gsc_canonical(a),gsc_canonical(changed)))
  }
})
