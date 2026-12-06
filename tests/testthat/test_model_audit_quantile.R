root_q_audit <- normalizePath(testthat::test_path("..", ".."))
source(file.path(root_q_audit, "R/model_audit/quantile_reference.R"))
q_scripts <- c("OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W.r", "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
q_env <- function(script, names) {
  e <- new.env(parent = globalenv())
  model_audit_extract_functions(file.path(root_q_audit, script), names, e)
  e$UNIV_AL_MODE <- FALSE; e$DISC_W_AL_MODE <- FALSE
  e$DISC_GAMSIG_OBJECTIVE_GUARD_LOG_FAILURES <- FALSE
  e$DISC_GAMSIG_OBJECTIVE_GUARD_ENABLED <- TRUE
  if (requireNamespace("expint", quietly = TRUE)) e$expint_E1 <- expint::expint_E1
  e
}

testthat::test_that("actual three legacy support maps have the AL limit", {
  for (script in q_scripts) {
    e <- q_env(script, c("log.g", "L.fn", "U.fn", "p.fn", "A.fn", "B.fn", "C.fn"))
    for (p in c(.05, .25, .5, .9, .95)) {
      testthat::expect_equal(e$p.fn(p, 0), p)
      testthat::expect_equal(e$A.fn(p, 0), (1-2*p)/(p*(1-p)))
      testthat::expect_equal(e$B.fn(p, 0), 2/(p*(1-p)))
      L <- e$L.fn(p); U <- e$U.fn(p)
      testthat::expect_equal(exp(e$log.g(L)), 1-p, tolerance = 1e-4)
      testthat::expect_equal(exp(e$log.g(U)), p, tolerance = 1e-4)
      for (g in c(.8*L, .8*U)) testthat::expect_true(e$p.fn(p,g)>0 && e$p.fn(p,g)<1)
    }
  }
})

testthat::test_that("active truncated-normal updates match quadrature including entropy", {
  testthat::skip_if_not_installed("truncnorm")
  for (script in q_scripts) {
    funcs <- c("update_sts")
    if (grepl("transfer_forecast", script)) funcs <- c(funcs, "disc_w_safe_mills_pos", "disc_w_pos_truncnorm_moments")
    e <- q_env(script, funcs)
    args <- list(y=c(-2, .3, 3), exps=c(0, -.2, .1), inv.uts=c(1, .8, 1.2),
                 c2.invb.absgam2.sigma=.7, c.invb.absgam=.6, c.a.invb.absgam=.1)
    if ("TTT" %in% names(formals(e$update_sts))) args$TTT <- 3L
    out <- do.call(e$update_sts, args)
    refs <- lapply(seq_along(out$sts.mu), function(i) model_audit_truncnorm_integral(out$sts.mu[i], out$sts.sig2[i]))
    testthat::expect_equal(out$E.sts, vapply(refs, `[[`, 0, "mean"), tolerance = 1e-8)
    testthat::expect_equal(out$E.sts2, vapply(refs, `[[`, 0, "second"), tolerance = 1e-8)
    testthat::expect_equal(out$tot.entrop, sum(vapply(refs, `[[`, 0, "entropy")), tolerance = 1e-8)
    e$UNIV_AL_MODE <- TRUE; e$DISC_W_AL_MODE <- TRUE
    al <- do.call(e$update_sts, args)
    testthat::expect_equal(al$E.sts, rep(0,3))
    testthat::expect_equal(al$E.sts2, rep(0,3))
    testthat::expect_equal(al$tot.entrop, 0)
  }
})

testthat::test_that("active three GIG updates match independent integrated moments", {
  testthat::skip_if_not_installed("expint")
  for (script in q_scripts) {
    e <- q_env(script, c("update_uts", "gig_entrop", if(grepl("transfer_forecast",script)) "Kprime_over_K_half" else "Kprime"))
    out <- e$update_uts(y=c(1.4,-.2),exps=c(.4,-.5),exps2=c(.5,.4),sts=c(.8,.2),sts2=c(.9,.3),
                      inv.sigma=c(.7,1.3),a2.invb.inv.sigma=c(.4,.9),invb.inv.sigma=c(.8,1.1),
                      c.invb.absgam=c(.25,-.15),c2.invb.absgam2.sigma=c(.55,.35))
    for(i in 1:2) {
      testthat::expect_equal(out$E.uts[i], model_audit_gig_integral(.5,out$uts.chi[i],out$uts.psi[i]),tolerance=1e-7)
      testthat::expect_equal(out$E.inv.uts[i], model_audit_gig_integral(.5,out$uts.chi[i],out$uts.psi[i],function(x)1/x),tolerance=1e-7)
    }
    ref_log <- sum(vapply(1:2,function(i)model_audit_gig_integral(.5,out$uts.chi[i],out$uts.psi[i],log),0))
    testthat::expect_equal(out$E.log.uts,ref_log,tolerance=1e-6)
  }
})

testthat::test_that("legacy transformed kernels include the proper Jacobian", {
  for(script in q_scripts) {
    e <- q_env(script,c("log.g","p.fn","A.fn","B.fn","C.fn","dq_transf"))
    p <- .35; e$p0 <- p; e$L <- -1; e$U <- 2; e$LL <- -.99; e$UU <- 1.99
    e$gamma_from_theta <- function(theta_g)e$LL+(e$UU-e$LL)*exp(-exp(theta_g))
    e$PriorGammaDens <- function(gamma,prior)1 # Constant proper support prior; normalizer cancels.
    e$prior_g <- c(0,1,4); e$prior_s <- c(2,1)
    e$nn <- 2; e$y <- c(.7,-.4); e$exps <- c(.2,-.1); e$exps2 <- e$exps^2+c(.1,.2)
    e$uts <- c(.8,1.1); e$inv.uts <- c(1.5,1.1); e$sts <- c(.4,.7); e$sts2 <- c(.3,.6)
    ts <- .2; tg <- -.4; sig <- exp(ts)
    univ <- identical(script,"OptimalModelSLexAL.r")
    gam_fun <- if(univ)e$gamma_from_theta else function(x)e$L+(e$U-e$L)*stats::plogis(x)
    gam <- gam_fun(tg); h<-1e-6
    logJ <- ts + log(abs((gam_fun(tg+h)-gam_fun(tg-h))/(2*h)))
    A<-e$A.fn(p,gam);B<-e$B.fn(p,gam);C<-e$C.fn(p,gam)
    # E[(y-eta-A v-C sigma |gamma| s)^2/v], expanded independently.
    sq <- (e$y^2-2*e$y*e$exps+e$exps2)*e$inv.uts -
      2*A*(e$y-e$exps) -2*C*sig*abs(gam)*e$sts*(e$y-e$exps)*e$inv.uts +
      A^2*e$uts+2*A*C*sig*abs(gam)*e$sts + C^2*sig^2*gam^2*e$sts2*e$inv.uts
    ref <- -(e$prior_s[1]+1)*log(sig)-e$prior_s[2]/sig -
      1.5*e$nn*log(sig)-.5*e$nn*log(B)-sum(e$uts)/sig-.5*sum(sq)/(sig*B)+logJ
    # Univ omits log(UU-LL), constant in coordinates; compare modulo that constant.
    if(univ)ref<-ref-log(e$UU-e$LL)
    testthat::expect_equal(e$dq_transf(ts,tg),ref,tolerance=1e-7)
  }
})

testthat::test_that("quantile conditional state factor matches direct Gaussian posterior", {
  e<-new.env(parent=globalenv());sys.source(file.path(root_q_audit,"R/unified/families/exdqlm_univar/02_model_spec.R"),e)
  y<-c(.3,-.2,.7,.1);F<-cbind(1,c(-.2,.1,.4,.8));R<-c(.5,.7,.4,.6);q<-c(.15,.08)
  m0<-c(.1,-.1);C0<-matrix(c(.8,.1,.1,.5),2)
  fit<-e$univar_theory_kalman_smoother(y,F,R,q,m0,C0)
  ref<-model_audit_quantile_dense_gaussian(y,F,R,q,m0,C0)
  testthat::expect_equal(fit$smooth_mean,ref$mean,tolerance=1e-9)
  for(t in 1:4){ii<-(2*t-1):(2*t);testthat::expect_equal(fit$smooth_cov[,,t],ref$covariance[ii,ii],tolerance=1e-9)
    if(t>1)testthat::expect_equal(fit$lag_cov[,,t],ref$covariance[ii-2,ii],tolerance=1e-9)}
})

testthat::test_that("active synthesis wrapper repairs crossed anchors reproducibly", {
  testthat::skip_if_not_installed("exdqlm")
  e<-new.env(parent=globalenv());sys.source(file.path(root_q_audit,"R/environmetrics/utils_data.R"),e);sys.source(file.path(root_q_audit,"R/environmetrics/02_helpers_core.R"),e)
  p<-c(.1,.5,.9);s<-stats::qnorm((1:51)/52)
  cube<-array(0,c(3,51,2))
  for(i in 1:3)for(h in 1:2)cube[i,,h]<-s+c(3,0,-3)[i]+h
  out<-e$post_exdqlm_synthesize_from_sample_cube(cube,p,n_samp=128,seed=472,grid_M=101)
  repeat_out<-e$post_exdqlm_synthesize_from_sample_cube(cube,p,n_samp=128,seed=472,grid_M=101)
  testthat::expect_true(all(apply(out$anchor_quantiles,2,function(x)all(diff(x)>=-1e-12))))
  testthat::expect_equal(out$anchor_quantiles, matrix(rep(1:2,each=3),3), tolerance=1e-12)
  testthat::expect_equal(out$draws,repeat_out$draws)
  testthat::expect_equal(dim(out$draws),c(128L,2L))
  testthat::expect_true(all(is.finite(out$draws)))
})


testthat::test_that("active Laplace scale moments agree with Gaussian integration", {
  e<-new.env(parent=globalenv());sys.source(file.path(root_q_audit,"R/disc_w/10_gamsig_laplace.R"),e)
  mu<-.3;v<-.25;out<-e$disc_w_exact_sigma_moments(c(mu,.1),diag(c(v,.2)))
  ref<-function(power)stats::integrate(function(z)exp(power*z)*stats::dnorm(z,mu,sqrt(v)),mu-12*sqrt(v),mu+12*sqrt(v),rel.tol=1e-11)$value
  testthat::expect_equal(out$E_sigma,ref(1),tolerance=1e-9)
  testthat::expect_equal(out$E_inv_sigma,ref(-1),tolerance=1e-9)
  testthat::expect_equal(out$E_log_sigma,mu)
})

testthat::test_that("multivariate forecast transformed kernels count every member", {
  for(script in q_scripts[-1]) {
    e<-q_env(script,c("log.g","p.fn","A.fn","B.fn","C.fn"))
    model_audit_extract_functions(file.path(root_q_audit,script),"dq_transf",e,occurrence=2L)
    e$p0<-.35;e$L<--1;e$U<-2;e$prior_s<-c(2,1);e$prior_g<-c(0,1,4)
    e$PriorGammaDens<-function(gamma,prior)1
    e$nn<-2L;e$k_forecast<-2L;e$num_mem_j<-2L
    e$y<-c(.7,-.4);e$ensembles_j<-matrix(c(.1,.8,.3,.5),ncol=1)
    e$exps<-c(.2,-.1,.3,.4);e$exps2<-e$exps^2+c(.1,.2,.15,.25)
    e$uts<-c(.8,1.1);e$inv.uts<-c(1.5,1.1);e$sts<-c(.4,.7);e$sts2<-c(.3,.6)
    e$uts_f<-c(.7,.8,.9,1);e$inv.uts_f<-c(1.7,1.5,1.3,1.2)
    e$sts_f<-c(.3,.5,.4,.6);e$sts2_f<-c(.2,.4,.3,.5)
    ts<-.2;tg<--.4;sig<-exp(ts);pi<-stats::plogis(tg);gam<-e$L+(e$U-e$L)*pi
    A<-e$A.fn(e$p0,gam);B<-e$B.fn(e$p0,gam);C<-e$C.fn(e$p0,gam)
    yy<-c(e$y,as.numeric(e$ensembles_j));eta<-c(e$exps[1:2],rep(e$exps[3:4],2))
    eta2<-c(e$exps2[1:2],rep(e$exps2[3:4],2));v<-c(e$uts,e$uts_f);iv<-c(e$inv.uts,e$inv.uts_f)
    s<-c(e$sts,e$sts_f);s2<-c(e$sts2,e$sts2_f)
    sq<-(yy^2-2*yy*eta+eta2)*iv-2*A*(yy-eta)-2*C*sig*abs(gam)*s*(yy-eta)*iv+
      A^2*v+2*A*C*sig*abs(gam)*s+C^2*sig^2*gam^2*s2*iv
    N<-length(yy);ref<--3*log(sig)-1/sig-1.5*N*log(sig)-.5*N*log(B)-sum(v)/sig-
      .5*sum(sq)/(sig*B)+ts+log(e$U-e$L)+log(pi)+log1p(-pi)
    testthat::expect_equal(e$dq_transf(ts,tg),ref,tolerance=1e-9)
  }
})

testthat::test_that("actual nonconjugate block has a reproducible quadrature benchmark", {
  for(pkg in c("crch","nimble","numDeriv"))testthat::skip_if_not_installed(pkg)
  a<-model_audit_quantile_ld_benchmark(root_q_audit,grid_n=81L,width=9)
  b<-model_audit_quantile_ld_benchmark(root_q_audit,grid_n=161L,width=10)
  testthat::expect_equal(a$fit$entrop,a$entropy_delta_reference,tolerance=1e-8)
  testthat::expect_true(is.finite(a$entropy_exact_gaussian))
  testthat::expect_lt(a$kernel_difference,1e-9)
  testthat::expect_equal(a$mode,a$independent_mode,tolerance=1e-5)
  testthat::expect_equal(a$covariance,a$independent_covariance,tolerance=5e-5)
  testthat::expect_equal(a$quadrature,b$quadrature,tolerance=1e-6)
  testthat::expect_equal(a$log_integral,b$log_integral,tolerance=1e-6)
  testthat::expect_true(all(is.finite(b$laplace_delta)))
  # Approximation error is measured, not required to vanish or be universally small.
  relative_error<-(b$laplace_delta-b$quadrature[names(b$laplace_delta)])/b$quadrature[names(b$laplace_delta)]
  testthat::expect_true(all(is.finite(relative_error)))
})


testthat::test_that("legacy objective collects the actual returned entropy fields", {
  lines<-readLines(file.path(root_q_audit,"OptimalModelSLexAL.r"),warn=FALSE)
  selected<-lines[grepl("^ *elbo <- elbo \\+sum\\(new.uts.out\\$tot.entrop",lines)]
  testthat::expect_length(selected,1L)
  e<-new.env(parent=globalenv());e$elbo<-0
  e$new.uts.out<-list(tot.entrop=matrix(c(.3,.4),1))
  e$new.sts.out<-list(tot.entrop=matrix(c(.5,.6),1))
  e$new.gamsig.out<-list(entrop=matrix(c(.7,.8),1))
  eval(parse(text=selected),e)
  testthat::expect_equal(e$elbo,3.3)
})


testthat::test_that("forecast covariate padding repeats the complete last row", {
  lines<-readLines(file.path(root_q_audit,"DISC_Optimal_Synth_Ranges_W_transfer_forecast.r"),warn=FALSE)
  selected<-lines[grepl("^ *matrix\\(rep\\(X_seg\\[nrow\\(X_seg\\), \\]",lines)]
  testthat::expect_length(selected,1L)
  e<-new.env(parent=globalenv())
  e$X_seg<-matrix(c(1,2,3,7,11,13),nrow=2,byrow=TRUE);e$pad_n<-2L
  actual<-eval(parse(text=selected),e)
  testthat::expect_equal(actual,matrix(c(7,11,13,7,11,13),nrow=2,byrow=TRUE))
})
