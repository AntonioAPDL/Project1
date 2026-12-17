library(testthat)
root<-normalizePath(testthat::test_path("..",".."))
source(file.path(root,"R/calibration/quantile_iteration_monitor.R"))
source(file.path(root,"R/calibration/quantile_restart.R"))
test_that("mutation discovery includes nested updates, branches and loop counters",{
  x<-quote({cur<-new;for(j in 1:3)if(j>1)new$x[j]<-cur$x[j];iter<-iter+1L})
  expect_setequal(qrc_written(x),c("cur","j","new","iter"))
  expect_null(qrc_root(quote(foo(x))))
  expect_false(qrc_plain(new.env()));expect_false(qrc_plain(list(f=function()1)))
})
test_that("bounded atomic writes preserve the last checkpoint on rejection",{
  path<-tempfile(fileext=".rds")
  cp<-list(kind="synthetic_quantile_restart_candidate_v1",identity=list(synthetic_fixture=TRUE),
    R_version=R.version.string,platform=R.version$platform,production_restart_authorized=FALSE)
  qrc_write(cp,path,1024^2);old<-readBin(path,"raw",file.info(path)$size)
  expect_identical(qrc_read(path,cp$identity),cp)
  expect_error(qrc_write(cp,path,1),"storage cap")
  expect_identical(readBin(path,"raw",file.info(path)$size),old)
  expect_false(any(grepl("pending",list.files(dirname(path),pattern=basename(path)))))
  expect_error(qrc_read(path,list(synthetic_fixture=FALSE)),"identity")
  z<-readRDS(path);z$payload_raw[1]<-as.raw(0);saveRDS(z,path)
  expect_error(qrc_read(path,cp$identity),"checksum")
})
test_that("restoration rejects static changes before writing mutable state",{
  frame<-list2env(list(y=1,iter=0L));body<-quote(iter<-iter+1L)
  cp<-list(identity=list(id="A"),body_sha256=qrc_hash(body),mutable_keys="iter",
    static_sha256=qrc_hash(list(y=1)),monitor=list(policy=list(mode="legacy")))
  monitor<-list2env(list(policy=list(mode="legacy")))
  frame$y<-2
  expect_error(qrc_restore(cp,frame,body,monitor,list(id="A"),globalenv()),"Static inputs")
  expect_identical(frame$iter,0L)
})

test_that("restart environment includes factor mode and excludes unrelated values",{
  before<-Sys.getenv(c("QUANTILE_SCALE_FACTOR_MODE","QRC_UNRELATED_VALUE"),unset=NA_character_)
  on.exit(for(n in names(before))if(is.na(before[[n]]))Sys.unsetenv(n)else
    do.call(Sys.setenv,setNames(list(before[[n]]),n)),add=TRUE)
  Sys.setenv(QUANTILE_SCALE_FACTOR_MODE="structured_ig",QRC_UNRELATED_VALUE="not_checkpointed")
  x<-qrc_environment()
  expect_identical(x[["QUANTILE_SCALE_FACTOR_MODE"]],"structured_ig")
  expect_false("QRC_UNRELATED_VALUE" %in% names(x))
  expect_true(qrc_plain(list(namespace_metadata=dplyr::vars)))
})
