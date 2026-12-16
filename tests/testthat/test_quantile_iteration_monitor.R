library(testthat)
root<-normalizePath(testthat::test_path("..",".."))
source(file.path(root,"R/calibration/quantile_iteration_monitor.R"))
source(file.path(root,"R/calibration/shared_quantile_consumer.R"))
fixture<-function(m=c(1,0),C=diag(2))list(blocks=list(history=list(mean=matrix(m,2,1),
  covariance=array(C,c(2,2,1)))),sigma=c(1,2),gamma=c(.1,-.1),latent=list(u=c(1,NA,2)))
test_that("state movement cannot hide behind equal squared norms",{
  z<-qim_compare(fixture(),fixture(c(0,1)))
  expect_equal(z$history$legacy_energy_change,0)
  expect_equal(z$history$mean_sd_rms,1);expect_equal(z$history$mean_sd_max,1)
})
test_that("state diagnostics respect a change of measurement units",{
  a<-fixture();b<-fixture(c(1.2,.3),diag(c(1.1,.8)))
  z<-qim_compare(a,b)
  for(o in c("a","b")){
    x<-get(o);x$blocks$history$mean<-10*x$blocks$history$mean
    x$blocks$history$covariance<-100*x$blocks$history$covariance;assign(o,x)
  }
  zz<-qim_compare(a,b)
  expect_equal(z$history$mean_sd_rms,zz$history$mean_sd_rms,tolerance=1e-13)
  expect_equal(z$history$covariance_relative_max,zz$history$covariance_relative_max,tolerance=1e-13)
})
test_that("source means cannot cancel parameter residuals and missing masks persist",{
  a<-fixture();b<-a;b$gamma<-a$gamma+c(.1,-.1)
  expect_equal(qim_compare(a,b)$gamma_scaled_by_source,c(.1,.1))
  b<-a;b$latent$u[2]<-1;expect_error(qim_compare(a,b),"mask changed")
})
test_that("observation-wise objective decomposition agrees with an independent oracle",{
  e<-new.env(parent=baseenv());sys.source(file.path(root,"R/model_audit/quantile_source_contracts.R"),e)
  v<-e$qsrc_m_fixture();v$new.theta.out$sm<-matrix(0,4,v$TT)
  z<-qim_objective(list2env(v),"keep")
  expect_equal(z$unscaled,e$qsrc_m_objective_reference(v),tolerance=1e-12)
  expect_equal(z$source_counts,c(4,10,10));expect_false(z$certified_fixed_model_ELBO)
  v$y[1,2]<-NA
  z<-qim_objective(list2env(v),"keep");expect_equal(z$source_counts,c(3,10,10))
})
test_that("predictive diagnostic observation leaves the fit RNG stream untouched",{
  set.seed(19);old<-.Random.seed
  qim_preserve_rng(function(){set.seed(99);rnorm(11)})
  expect_identical(.Random.seed,old)
})
test_that("one extra copied sweep measures a map residual without replacing the fit",{
  e<-new.env(parent=globalenv());e$new.theta.out<-list(sm=matrix(c(1,0),2,1),sC=array(diag(2),c(2,2,1)))
  e$new.gamsig.out<-list(E.sigma=c(1,2),E.gam=c(.1,-.1));e$iter<-4L;e$max_iter<-4L
  e$new.uts.out<-list(E.uts=c(1,NA,2));body<-quote({new.theta.out$sm<-new.theta.out$sm+.1;iter<-iter+1L})
  out<-tempfile();dir.create(out)
  old<-qim_hash(qim_state(e));z<-qim_witness(e,body,NULL,out)
  expect_equal(z$witness_iteration,5);expect_equal(e$iter,4)
  expect_identical(qim_hash(qim_state(e)),old);expect_false(z$accepted_fit_replaced)
})
test_that("scaled fixed point screening requires each consumed block and source",{
  a<-fixture();z<-qim_compare(a,a)
  expect_true(qim_screen(z));expect_false(qim_screen(NULL))
  for(name in c("mean_sd_rms","mean_sd_max","covariance_relative_max")) {
    bad<-z;bad$history[[name]]<-1;expect_false(qim_screen(bad))
  }
  bad<-z;bad$sigma_relative_by_source[2]<-.01;expect_false(qim_screen(bad))
  bad<-z;bad$gamma_scaled_by_source[2]<-.01;expect_false(qim_screen(bad))
  bad<-z;bad$consumed_factor_moment_max<-.01;expect_false(qim_screen(bad))
  bad<-z;bad$latent$u$maximum<-.01;expect_false(qim_screen(bad))
})
test_that("legacy observation remains opt in and numerical policies are explicit",{
  old<-Sys.getenv("QUANTILE_ITERATION_POLICY",unset=NA_character_)
  on.exit(if(is.na(old))Sys.unsetenv("QUANTILE_ITERATION_POLICY")else Sys.setenv(QUANTILE_ITERATION_POLICY=old))
  Sys.unsetenv("QUANTILE_ITERATION_POLICY");out<-tempfile();dir.create(out)
  monitor<-qim_new("U",.5,out,integer())
  expect_identical(monitor$policy$mode,"legacy");expect_false(monitor$finished)
  path<-tempfile(fileext=".json")
  jsonlite::write_json(list(mode="scaled_map_v1",minimum_sweeps=10L,consecutive=5L,
    tolerances=qim_default_tolerances()),path,auto_unbox=TRUE)
  Sys.setenv(QUANTILE_ITERATION_POLICY=path)
  expect_identical(qim_new("U",.5,out,integer())$policy$mode,"scaled_map_v1")
  jsonlite::write_json(list(mode="silently_loosen",minimum_sweeps=10L,consecutive=5L,
    tolerances=qim_default_tolerances()),path,auto_unbox=TRUE)
  expect_error(qim_new("U",.5,out,integer()),"Invalid numerical")
})
test_that("a stopping declaration needs consecutive full sweeps and can reset",{
  owner<-new.env(parent=globalenv());sys.source(file.path(root,"R/calibration/quantile_iteration_monitor.R"),owner)
  owner$qim_objective<-function(...)list(certified_fixed_model_ELBO=FALSE)
  out<-tempfile();dir.create(out);policy<-tempfile(fileext=".json")
  jsonlite::write_json(list(mode="scaled_map_v1",minimum_sweeps=3L,consecutive=2L,
    tolerances=qim_default_tolerances()),policy,auto_unbox=TRUE)
  old<-Sys.getenv("QUANTILE_ITERATION_POLICY",unset=NA_character_)
  on.exit(if(is.na(old))Sys.unsetenv("QUANTILE_ITERATION_POLICY")else Sys.setenv(QUANTILE_ITERATION_POLICY=old))
  Sys.setenv(QUANTILE_ITERATION_POLICY=policy)
  m<-owner$qim_new("U",.5,out,integer());e<-new.env(parent=globalenv())
  e$new.theta.out<-list(sm=matrix(c(1,0),2,1),sC=array(diag(2),c(2,2,1)))
  e$new.gamsig.out<-list(E.sigma=1,E.gam=0,factors=list());e$max_iter<-10L
  e$min_total_iters<-1L;e$crit_ELBO<-0;e$conv.check<-0;e$tol2<-.001;e$FLAG<-FALSE
  e$iter<-1L;m$start(e);m$end(e);expect_false(m$finished);expect_true(m$continue(e))
  e$iter<-2L;m$end(e);expect_false(m$finished)
  e$new.theta.out$sm[1,1]<-2;e$iter<-3L;m$end(e);expect_equal(m$streak,0L)
  e$iter<-4L;m$end(e);expect_false(m$finished)
  e$iter<-5L;m$end(e);expect_true(m$finished);expect_false(m$continue(e))
  expect_false(e$FLAG);expect_equal(m$first_legacy_satisfied,1L)
})
