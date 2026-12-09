source(testthat::test_path("..","..","R/calibration/shared_quantile_consumer.R"))

testthat::test_that("zero-loading auxiliaries give the observed-row Gaussian conditional", {
  d<-4L;q<-3L;Tn<-5L
  C<-matrix(.08,d,d)+diag(seq(.6,.9,length.out=d));a<-seq(-.3,.5,length.out=d)
  F<-matrix(seq(-.2,.7,length.out=d*q),d,q);V<-matrix(.03,q,q)+diag(c(.2,.4,.7));y<-c(.2,NA,.9)
  x<-list(y=matrix(rep(y,Tn),q,Tn),ex_f=matrix(.02,q,Tn),FF=array(rep(F,Tn),c(d,q,Tn)),ex_q=array(rep(V,Tn),c(q,q,Tn)))
  z<-shared_quantile_state_arguments(x);keep<-c(1L,3L)
  update<-function(F,V,y,o) {
    Q<-t(F)%*%C%*%F+V;gain<-C%*%F%*%solve(Q)
    list(m=a+drop(gain%*%(y-drop(t(F)%*%a)-o)),C=C-gain%*%t(F)%*%C)
  }
  small<-update(F[,keep],V[keep,keep],y[keep],rep(.02,2))
  full<-update(z$FF[,,1],z$ex_q[,,1],z$y[,1],z$ex_f[,1])
  testthat::expect_equal(full,small,tolerance=1e-13)
  testthat::expect_equal(z$ex_q[2,,1],c(0,1,0))
  testthat::expect_true(all(z$FF[,2,]==0))
})

testthat::test_that("absent days carry the complete predicted state law", {
  x<-list(y=matrix(NA_real_,2,1),ex_f=matrix(NA_real_,2,1),FF=array(1,c(3,2,1)),ex_q=array(NA_real_,c(2,2,1)))
  z<-shared_quantile_state_arguments(x)
  testthat::expect_equal(z$FF,array(0,c(3,2,1)))
  testthat::expect_equal(z$ex_q[,,1],diag(2))
  C<-diag(c(.2,.3,.5));F<-z$FF[,,1];K<-C%*%F%*%solve(t(F)%*%C%*%F+z$ex_q[,,1])
  testthat::expect_equal(K,matrix(0,3,2));testthat::expect_identical(C-K%*%t(F)%*%C,C)
})

testthat::test_that("complete state arguments are untouched and non-NA failures rejected", {
  x<-list(y=matrix(1:6,2),ex_f=matrix(.2,2,3),FF=array(.3,c(3,2,3)),ex_q=array(.4,c(2,2,3)))
  testthat::expect_identical(shared_quantile_state_arguments(x),x)
  for(value in c(Inf,-Inf,NaN)) {x$y[1]<-value;testthat::expect_error(shared_quantile_state_arguments(x),"explicit NA")}
})

testthat::test_that("masked latent functions update only observed coordinates", {
  fake<-function(y,exps,inv.uts,c2.invb.absgam2.sigma,c.invb.absgam,c.a.invb.absgam,TTT)
    list(E.sts=y-exps,E.sts2=(y-exps)^2,sts.mu=y,sts.sig2=rep(1,TTT),tot.entrop=TTT)
  wrapped<-shared_quantile_wrap_latent(fake,"update_sts")
  out<-wrapped(c(1,NA,4),c(.2,.5,.9),rep(1,3),2,3,4,3L)
  testthat::expect_equal(out$E.sts,c(.8,NA,3.1));testthat::expect_equal(out$tot.entrop,2L)
  testthat::expect_equal(out$observed_count,2L);testthat::expect_identical(out$observed_mask,c(TRUE,FALSE,TRUE))
  args<-list(y=1:3,exps=rep(.2,3),inv.uts=rep(1,3),c2.invb.absgam2.sigma=2,c.invb.absgam=3,c.a.invb.absgam=4,TTT=3L)
  testthat::expect_identical(do.call(wrapped,args),do.call(fake,args))
})

testthat::test_that("all-source missing initialization days remain NA without response filling", {
  y<-matrix(c(1,3,NA,NA,5,NA),2,3)
  testthat::expect_equal(shared_quantile_observed_col_means(y),c(2,NA,5))
})

testthat::test_that("quantile run rejects production variants and arbitrary probability grids", {
  testthat::expect_error(shared_quantile_run(".",".",tempfile(),"N-U-T1",.5),"Unknown")
  testthat::expect_error(shared_quantile_run(".",".",tempfile(),"AL-U-T1",.12),"seven")
})

testthat::test_that("historical selection preserves forecast state moments for the scale coordinate", {
  env<-new.env(parent=environment(shared_quantile_mask_factor_update))
  env$qsc_native_support<-function(p0)c(-2,2)
  env$qfe_update<-function(...)list(received=list(...))
  fn<-shared_quantile_mask_factor_update;environment(fn)<-env
  f<-list2env(list(y=c(1,NA,3),nn=3L,prior_g=c(0,1,1),prior_s=c(2,1),
    exps=c(.1,.2,.3,.4,.5),exps2=c(.11,.22,.33,.44,.55),sts=rep(.1,3),sts2=rep(.1,3),
    uts=rep(1,3),inv.uts=rep(1,3),Climate_Center=TRUE,ensembles_j=matrix(1,2,2),
    num_mem_j=2L,k_forecast=2L,sts_f=matrix(.1,2,2),sts2_f=matrix(.2,2,2),
    uts_f=matrix(1,2,2),inv.uts_f=matrix(1,2,2),DISC_W_AL_MODE=TRUE,j=2L,iter=1L))
  z<-fn(f,"drop",.5,c(-1,1))$received
  testthat::expect_equal(z$nn,2L);testthat::expect_equal(z$y,c(1,3))
  testthat::expect_equal(z$exps,c(.1,.3,.4,.5));testthat::expect_equal(z$exps2,c(.11,.33,.44,.55))
  testthat::expect_identical(z$source_id,"drop/2")
})

testthat::test_that("observed objective agrees with the independent complete-data source reference", {
  e<-new.env(parent=baseenv());sys.source(testthat::test_path("..","..","R/model_audit/quantile_source_contracts.R"),e)
  v<-e$qsrc_m_fixture();v$new.theta.out$sm<-matrix(0,4L,v$TT)
  frame<-list2env(v,parent=baseenv())
  expected<-e$qsrc_m_objective_reference(v)/(v$TT*3+sum(v$ranges*v$num_mem))/4
  testthat::expect_equal(shared_quantile_observed_objective(frame,"drop"),expected,tolerance=1e-12)
})

testthat::test_that("observed-only initialization skips leading and interior absent days", {
  e<-new.env(parent=baseenv());e$make_df_mat<-function(...)matrix(.1,1L,1L)
  fn<-function(y,model,df,dim.df,s.priors,just.lik)stop("complete delegate")
  environment(fn)<-e;wrapped<-shared_quantile_wrap_initial_filter(fn)
  model<-list(m0=.8,C0=matrix(.5),GG=array(.9,c(1L,1L,4L)),FF=array(1,c(1L,1L,4L)))
  z<-wrapped(c(NA,1,NA,NA),model,.95,1L,list(l0=2,S0=.7))
  testthat::expect_equal(z$m[1,],.72);testthat::expect_equal(z$s[1],.7)
  testthat::expect_equal(z$m[3,],.9*z$m[2,]);testthat::expect_equal(z$m[4,],.9*z$m[3,])
  testthat::expect_equal(z$s[2:4],rep(z$s[2],3));testthat::expect_equal(z$observed_count,1L)
  testthat::expect_error(wrapped(rep(1,4),model,.95,1L,list(l0=2,S0=.7)),"complete delegate")
})

testthat::test_that("diagnostics omit absent history cells while retaining genuine failures", {
  y<-matrix(c(1,NA,3,4),2,2);values<-c(2,NA,NA,8)
  testthat::expect_identical(shared_quantile_guard_values(values,"history",y),c(2,NA,8))
  testthat::expect_identical(shared_quantile_guard_values(values,"forecast",y),values)
  testthat::expect_identical(shared_quantile_guard_values(values,"history",matrix(1,2,2)),values)
  testthat::expect_error(shared_quantile_guard_values(values[1:3],"history",y),"mask differ")
  fake<-function(values,block,y_history) {
    add<-function(values,block) {vals<-as.numeric(values);c(n=length(vals),bad=sum(!is.finite(vals)))}
    add(values,block)
  }
  wrapped<-shared_quantile_wrap_pseudodata_guard(fake)
  testthat::expect_equal(wrapped(values,"history",y),c(n=3,bad=1))
  testthat::expect_equal(wrapped(values,"forecast",y),c(n=4,bad=2))
  testthat::expect_identical(wrapped(1:4,"history",matrix(1,2,2)),fake(1:4,"history",matrix(1,2,2)))
})
