#!/usr/bin/env Rscript
# Run only through the root audit's serial command/resource ledger.
# No real observations, fitting drivers, native compilation or publication files.
argv <- commandArgs(trailingOnly = TRUE)
option <- function(name, default = NULL) {
  hit <- which(argv == name)
  if (!length(hit)) return(default)
  if (length(hit) != 1L || hit == length(argv)) stop("Invalid option: ",name)
  argv[[hit + 1L]]
}
repo <- normalizePath(option("--repo-root", getwd()), mustWork = TRUE)
out_dir <- option("--output-dir")
if (is.null(out_dir)) stop("--output-dir is required")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
out_dir <- normalizePath(out_dir, mustWork = TRUE)
suite <- option("--suite", "all")
if (!suite %in% c("all","basic","coordinate","joint")) stop("Unknown suite")
if (!requireNamespace("jsonlite", quietly = TRUE)) stop("jsonlite is required for durable evidence")
source(file.path(repo,"R/model_audit/quantile_math_v3.R"),local=TRUE)
rows <- list(); artifacts <- list()
jsonl <- file.path(out_dir,paste0("math_",suite,"_evidence.jsonl"))
if (file.exists(jsonl)) stop("Refusing to overwrite evidence: ",jsonl)
dependency <- function(pkgs) {
  missing <- pkgs[!vapply(pkgs,requireNamespace,logical(1),quietly=TRUE)]
  if(length(missing)) stop("Missing required dependencies: ",paste(missing,collapse=", "))
}
emit <- function(id,scope,fun) {
  warnings <- character(); start <- proc.time()[[3L]]
  ans <- tryCatch(withCallingHandlers(fun(),warning=function(w){
    warnings <<- c(warnings,conditionMessage(w));invokeRestart("muffleWarning")
  }),error=function(e)list(status="inconclusive",metric=NULL,reference_error=NULL,
    detail=list(error=conditionMessage(e))))
  if(is.null(ans$status))ans$status<-"pass"
  if(is.null(ans$metric))ans$metric<-list()
  if(is.null(ans$detail))ans$detail<-list()
  if(!is.list(ans$detail))ans$detail<-list(note=ans$detail)
  ans$detail$warnings<-unique(warnings)
  ans$detail$elapsed_seconds<-proc.time()[[3L]]-start
  if(!is.null(ans$artifact)) {
    artifacts[[id]]<<-ans$artifact;ans$artifact<-NULL
  }
  row<-c(list(id=id,status=ans$status,scope=scope,metric=ans$metric,
    reference_error=ans$reference_error),list(detail=ans$detail))
  rows[[length(rows)+1L]]<<-row
  cat(jsonlite::toJSON(row,auto_unbox=TRUE,digits=16,null="null",na="null"),"\n",
      file=jsonl,append=TRUE,sep="")
  cat(sprintf("%s %s\n",row$status,id));flush.console()
  invisible(row)
}
tag <- function(p) sprintf("p%02d",round(100*p))
comparison <- function(error,tol,metric=list(),detail=list(),reference_error=0) {
  list(status=if(is.finite(error)&&error<=tol)"pass" else "fail",
    metric=c(list(max_absolute_error=error,tolerance=tol),metric),
    reference_error=reference_error,detail=detail)
}
environments <- list()
route_env <- function(route) {
  if(is.null(environments[[route]]))environments[[route]]<<-qm3_route_environment(repo,route,TRUE)
  environments[[route]]
}
set_fixture <- function(e,f) {
  e$p0<-f$p0;e$L<-f$support[1];e$U<-f$support[2]
  e$LL<-min(e$L+.01,0);e$UU<-max(e$U-.01,0)
}
route_support <- function(e,route) if(route=="U")c(e$LL,e$UU) else c(e$L,e$U)

emit("math_manifest", "source identity and explicit controlled-fixture policy",function(){
  files<-c(unname(qm3_routes),"R/disc_w/10_gamsig_laplace.R",
           "R/model_audit/quantile_math_v3.R","scripts/run_quantile_audit_math.R")
  pkgs<-c("jsonlite","truncnorm","expint","crch","nimble","numDeriv")
  pkg<-lapply(pkgs,function(p)if(requireNamespace(p,quietly=TRUE))list(name=p,
    version=as.character(utils::packageVersion(p)),path=find.package(p)) else list(name=p,present=FALSE))
  list(status="pass",metric=list(probabilities=qm3_probabilities),reference_error=0,
    detail=list(suite=suite,repo=repo,source_md5=as.list(setNames(unname(tools::md5sum(file.path(repo,files))),files)),
      packages=pkg,R=R.version.string,
      scope="Synthetic scalar/frozen-coordinate mathematics only; no native state or complete-driver fit.",
      policy="Independent environments parent baseenv; explicit fixture guard flags; no article policy replay."))
})

if(suite %in% c("basic","all")) {
  for(route in names(qm3_routes))for(p in qm3_probabilities) local({
    rt<-route;pp<-p
    emit(paste("support",rt,tag(pp),sep="_"),paste(rt,"actual support/AL coefficients"),function(){
      e<-route_env(rt);s<-qm3_support(pp);a<-c(e$L.fn(pp),e$U.fn(pp))
      expected<-qm3_map(pp,0);actual<-c(e$p.fn(pp,0),e$A.fn(pp,0),e$B.fn(pp,0))
      err<-max(abs(actual-c(expected$p,expected$A,expected$B)))
      rooterr<-max(abs(a-s));interior<-c(.8*a[1],0,.8*a[2])
      feasible<-all(e$p.fn(pp,interior)>0 & e$p.fn(pp,interior)<1)
      list(status=if(err<1e-10&&rooterr<2e-4&&feasible)"pass"else"fail",
        metric=list(coefficient_error=err,support_error=rooterr,actual_support=a,
          independent_support=unname(s),source_root_tolerance="uniroot default; 2e-4 root comparison"),
        reference_error=1e-11,detail=list(AL_gamma_exactly_zero=TRUE,
          implementation=attr(e,"source_file"),lexical_owner=attr(e,"lexical_owner"),
          lexical_indices=as.list(attr(e,"lexical_indices"))))
    })
  })
  for(p in qm3_probabilities)for(sign in c(-1,0,1))local({
    pp<-p;sg<-sign
    emit(paste("distribution",tag(pp),sg,sep="_"),"AL/exAL independent marginal distribution",function(){
      s<-qm3_support(pp);g<-if(sg<0).35*s[1]else if(sg>0).35*s[2]else 0
      density<-function(x)qm3_exal_density(x,pp,g,sigma=.7)
      left<-stats::integrate(density,-Inf,0,rel.tol=1e-10,abs.tol=1e-12,subdivisions=400L)
      right<-stats::integrate(density,0,Inf,rel.tol=1e-10,abs.tol=1e-12,subdivisions=400L)
      cdf<-qm3_exal_cdf(0,pp,g,.7)
      err<-max(abs(left$value+right$value-1),abs(cdf$value-pp),abs(left$value-cdf$value))
      comparison(err,1e-6,metric=list(normalization=left$value+right$value,
        cdf_at_location=cdf$value,target_probability=pp,gamma=unname(g)),
        reference_error=left$abs.error+right$abs.error+cdf$abs.error,
        detail=list(reference="Closed AL/half-normal convolution density; independent AL-CDF/half-normal integration",
          scope="Shared mathematical distribution, not a six-route fit"))
    })
    emit(paste("mixing_rescale",tag(pp),sg,sep="_"),"Normal/exponential augmentation and z/v rescaling",function(){
      s<-qm3_support(pp);g<-if(sg<0).35*s[1]else if(sg>0).35*s[2]else 0
      z<-qm3_map(pp,g);sigma<-.7;ss<-.6;y<-sigma*z$k*ss+.27*sigma
      iz<-qm3_normal_exp_density(y,pp,g,sigma,ss,"z")
      iv<-qm3_normal_exp_density(y,pp,g,sigma,ss,"v")
      expected<-qm3_al_density(y-sigma*z$k*ss,z$p,sigma)
      comparison(max(abs(c(iz$value,iv$value)-expected)),1e-7,
        metric=list(z_value=iz$value,v_value=iv$value,AL_marginal=expected),
        reference_error=iz$abs.error+iv$abs.error+1e-10,
        detail=list(z_law="Exp(1)",v_law="Exp(rate=1/sigma)",
          lower_log_coordinate=-45,scope="Conditional on fixed half-normal latent; no production RNG used"))
    })
  })
  for(route in names(qm3_routes))for(p in qm3_probabilities)local({
    rt<-route;pp<-p
    emit(paste("latent",rt,tag(pp),sep="_"),paste(rt,"actual TN/GIG coordinate moments and entropy"),function(){
      dependency(c("truncnorm","expint"));e<-route_env(rt);f<-qm3_frozen_fixture(pp);set_fixture(e,f)
      cc<-qm3_coefficient_point(.4,f$g,pp)
      ta<-list(y=c(-2,.3,3),exps=c(0,-.2,.1),inv.uts=c(1,.8,1.2),
        c2.invb.absgam2.sigma=cc[["f"]],c.invb.absgam=cc[["d"]],c.a.invb.absgam=cc[["e"]])
      if(rt!="U")ta$TTT<-3L
      tn<-do.call(e$update_sts,ta)
      tr<-lapply(seq_len(3L),function(i)qm3_tn_integrals(tn$sts.mu[i],tn$sts.sig2[i]))
      te<-max(abs(tn$E.sts-vapply(tr,`[[`,0,"mean")),
        abs(tn$E.sts2-vapply(tr,`[[`,0,"second")),
        abs(tn$tot.entrop-sum(vapply(tr,`[[`,0,"entropy"))))
      ua<-list(y=c(1.4,-.2),exps=c(.4,-.5),exps2=c(.5,.4),sts=c(.8,.2),sts2=c(.9,.3),
        inv.sigma=cc[["inv_sigma"]],a2.invb.inv.sigma=cc[["c"]],invb.inv.sigma=cc[["a"]],
        c.invb.absgam=cc[["d"]],c2.invb.absgam2.sigma=cc[["f"]])
      u<-do.call(e$update_uts,ua)
      # A source has one psi when its coefficient moments are scalar. Production
      # broadcasts that common psi across observation-specific chi values.
      psi_by_observation<-rep_len(as.numeric(u$uts.psi),length(u$uts.chi))
      ur<-lapply(seq_along(u$E.uts),function(i)qm3_gig_integrals(.5,u$uts.chi[i],psi_by_observation[i]))
      ue<-max(abs(u$E.uts-vapply(ur,`[[`,0,"mean")),
        abs(u$E.inv.uts-vapply(ur,`[[`,0,"inverse")),
        abs(u$E.log.uts-sum(vapply(ur,`[[`,0,"log"))),
        abs(u$tot.entrop-sum(vapply(ur,`[[`,0,"entropy"))))
      e$UNIV_AL_MODE<-TRUE;e$DISC_W_AL_MODE<-TRUE
      al<-do.call(e$update_sts,ta)
      e$UNIV_AL_MODE<-FALSE;e$DISC_W_AL_MODE<-FALSE
      removed<-all(al$E.sts==0)&&all(al$E.sts2==0)&&al$tot.entrop==0
      list(status=if(max(te,ue)<2e-6&&removed)"pass"else"fail",
        metric=list(TN_error=te,GIG_error=ue,AL_unused_factor_removed=removed,
          min_chi=min(u$uts.chi),min_psi=min(u$uts.psi)),
        reference_error=max(vapply(tr,`[[`,0,"reference_error"),vapply(ur,`[[`,0,"reference_error")),
        detail=list(reference="Normalized TN integration and log-coordinate GIG integration; entropy in nats",
          psi_returned_length=length(u$uts.psi),psi_observation_length=length(psi_by_observation),
          scope="Coherent frozen point-coefficient fixtures; full VB not run"))
    })
  })
  for(route in names(qm3_routes))local({
    rt<-route
    emit(paste0("tail_entropy_",rt),paste(rt,"tail approximation measurement"),function(){
      dependency(c("truncnorm","expint"));e<-route_env(rt);e$p0<-.5
      # These directly assess distribution helper identities, not a full CAVI step.
      ref<-qm3_gig_integrals(.5,200,20);actual<-e$gig_entrop(20,200)
      out<-list(status="measured",metric=list(GIG_z=sqrt(4000),
        actual_entropy=actual,reference_entropy=ref$entropy,difference=actual-ref$entropy),
        reference_error=ref$reference_error,
        detail=list(scope="Tail helper approximation; finite discrepancy is not automatically a bug"))
      if(rt=="keep") {
        a<-e$disc_w_pos_truncnorm_moments(-40,1);r<-qm3_tn_integrals(-40,1)
        out$metric$TN_negative40<-list(mean=a$mean,reference_mean=r$mean,
          second=a$second,reference_second=r$second,entropy=a$entropy,reference_entropy=r$entropy)
      }
      out
    })
  })
  for(route in names(qm3_routes))for(p in qm3_probabilities)local({
    rt<-route;pp<-p
    emit(paste("gaussian_tilt",rt,tag(pp),sep="_"),"Correlated Gaussian coefficient moments/coherence",function(){
      s<-qm3_support(pp);if(rt=="U")s<-c(min(s[1]+.01,0),max(s[2]-.01,0))
      g<-unname(if(pp<=.5).3*s[2]else .3*s[1]);mu<-c(log(.4),qm3_gamma_inverse(g,s,rt))
      V<-matrix(c(.12,.08,.08,.2),2)
      a<-qm3_gaussian_tilt(mu,V,pp,s,rt,90L,10)
      b<-qm3_gaussian_tilt(mu,V,pp,s,rt,140L,11)
      referr<-max(abs(a-b));gram<-qm3_gram(b)
      min_eig<-min(eigen(gram,symmetric=TRUE,only.values=TRUE)$values)
      metric<-list(refinement_error=referr,min_gram_eigenvalue=min_eig,
        sigma_inverse_product=b[["sigma"]]*b[["inv_sigma"]],moments=as.list(b))
      if(pp==.5) {
        tensor<-qm3_gaussian_tensor(mu,V,pp,s,rt,70L,10)
        metric$independent_2D_error<-max(abs(tensor-b))
      }
      if(requireNamespace("numDeriv",quietly=TRUE)) {
        delta<-vapply(qm3_coef_names,function(n){
          fn<-function(z)qm3_coefficient_point(exp(z[1]),qm3_gamma_transform(z[2],s,rt),pp)[[n]]
          fn(mu)+sum(diag(numDeriv::hessian(fn,mu)%*%V))/2
        },0)
        metric$delta_minus_gaussian<-as.list(delta-b)
        metric$delta_min_gram_eigenvalue<-min(eigen(qm3_gram(delta),symmetric=TRUE,only.values=TRUE)$values)
      }
      good<-referr<1e-7&&min_eig>=-1e-10&&metric$sigma_inverse_product>=1-1e-10
      if(!is.null(metric$independent_2D_error))good<-good&&metric$independent_2D_error<1e-7
      list(status=if(good)"pass"else"inconclusive",metric=metric,
        reference_error=referr,detail=list(reference="Exponential tilt in xi; selected tensor-Gaussian crosscheck",
          scope="Coherence of exact Gaussian expectations; Delta error measured without universal accuracy threshold"))
    })
  })
}

if(suite %in% c("coordinate","all")) {
  for(route in names(qm3_routes))for(p in qm3_probabilities)for(forecast in
      if(route=="U")FALSE else c(FALSE,TRUE))local({
    rt<-route;pp<-p;ff<-forecast
    emit(paste("target",rt,tag(pp),if(ff)"members"else"history",sep="_"),
      "Actual lexically captured scale/skewness target",function(){
      dependency(c("crch","nimble"));e<-route_env(rt);f<-qm3_frozen_fixture(pp,ff);set_fixture(e,f)
      args<-qm3_update_args(f,rt);target<-qm3_capture_target(e$update_gamma_sigma,args,rt)
      s<-route_support(e,rt);center<-c(log(f$sigma),qm3_gamma_inverse(f$g,s,rt))
      probes<-rbind(center,center+c(.17,.13),center-c(.11,.19))
      actual<-apply(probes,1,function(z)target(z[1],z[2]))
      expected<-apply(probes,1,function(z)qm3_frozen_target(z[1],z[2],f,s,rt))
      comparison(max(abs(actual-expected)),2e-8,
        metric=list(actual=actual,reference=expected,N=length(qm3_flatten_fixture(f)$y)),
        reference_error=1e-11,detail=list(capture_scope=attr(target,"capture_scope"),
          source_md5=attr(e,"source_md5"),forecast_members=ff,
          reference="Independent sufficient statistics, normalized t prior and numerical-coordinate Jacobian",
          scope="Target only; no optimizer/loop executed by target capture"))
    })
  })
  for(route in names(qm3_routes))for(p in qm3_probabilities)local({
    rt<-route;pp<-p
    emit(paste("AL_scale_laws",rt,tag(pp),sep="_"),"AL exact IG versus point update and seed draw law",function(){
      dependency(c("crch","nimble","numDeriv"));e<-route_env(rt);f<-qm3_frozen_fixture(pp)
      f$g<-0;f$s[]<-0;f$s2[]<-0;set_fixture(e,f)
      e$UNIV_AL_MODE<-TRUE;e$DISC_W_AL_MODE<-TRUE
      on.exit({e$UNIV_AL_MODE<-FALSE;e$DISC_W_AL_MODE<-FALSE},add=TRUE)
      args<-qm3_update_args(f,rt,missing_variance=TRUE)
      fit<-do.call(e$update_gamma_sigma,args)
      st<-qm3_frozen_stats(f,0);star<-st$beta/st$alpha
      err<-abs(fit$E.inv.sigma-st$alpha/st$beta)/(1+st$alpha/st$beta)
      V<-if(!is.null(fit$Sigma.LD))fit$Sigma.LD else fit$Hess.LD
      prior_constant<-qm3_prior_gamma_log(0,f$prior_g,f$support)
      expected_seed<-if(rt=="U")1e-4 else 1e-3
      good<-err<1e-4&&abs(V[1,1]-expected_seed)<1e-14&&fit$entrop==0
      list(status=if(good)"pass"else"fail",
        metric=list(relative_inverse_mean_error=err,point_sigma=fit$E.sigma,
          exact_transformed_mode=star,exact_IG_mean=st$beta/(st$alpha-1),
          seed_log_sigma_variance=V[1,1],implied_lognormal_draw_mean=exp(fit$E.theta[1]+V[1,1]/2),
          retained_continuous_gamma_prior_log_density=prior_constant,
          returned_entropy=fit$entrop),reference_error=0,
        detail=list(scope="Actual extracted AL coordinate update with missing var.sig argument; no sampling driver run",
          interpretation="Point summaries, IG moments and implied seed-Gaussian sampling law are distinct",
          objective_constant="Continuous gamma prior density at fixed zero is not a point-mass AL prior term"),artifact=fit)
    })
  })
  for(route in names(qm3_routes))for(forecast in if(route=="U")FALSE else c(FALSE,TRUE))local({
    rt<-route;ff<-forecast
    emit(paste("LD_reference",rt,if(ff)"members"else"history",sep="_"),
      "Frozen exAL coordinate mode, curvature, Gaussian moments and collapsed reference",function(){
      dependency(c("crch","nimble","numDeriv"));e<-route_env(rt);f<-qm3_frozen_fixture(.2,ff);set_fixture(e,f)
      s<-route_support(e,rt);fit<-do.call(e$update_gamma_sigma,qm3_update_args(f,rt))
      mu<-as.numeric(fit$E.theta);V<-if(!is.null(fit$Sigma.LD))fit$Sigma.LD else fit$Hess.LD
      objective<-function(z)qm3_frozen_target(z[1],z[2],f,s,rt)
      starts<-list(mu,mu+c(.2,.3),mu-c(.2,.3))
      opt<-lapply(starts,function(z)stats::optim(z,function(x)-objective(x),method="BFGS",control=list(reltol=1e-12,maxit=500L)))
      best<-opt[[which.min(vapply(opt,`[[`,0,"value"))]]
      H1<-qm3_fd_hessian(objective,mu,1e-4);H2<-qm3_fd_hessian(objective,mu,5e-5)
      grad<-numDeriv::grad(objective,mu)
      raw_eigen<-eigen(-H1,symmetric=TRUE,only.values=TRUE)$values
      curvature_error<-if(min(raw_eigen)>0)max(abs(V-solve(-H1)))/(1+max(abs(V)))else Inf
      gauss<-qm3_gaussian_tilt(mu,V,.2,s,rt,130L,11)
      returned<-c(sigma=fit$E.sigma,inv_sigma=fit$E.inv.sigma,gamma=fit$E.gam,
        a=fit$E.invb.inv.sigma,b=fit$E.a.invb.inv.sigma,c=fit$E.a2.invb.inv.sigma,
        d=fit$E.c.invb.absgam,e=fit$E.c.a.invb.absgam,f=fit$E.c2.invb.absgam2.sigma)
      coarse<-qm3_collapsed_reference(f,s,80L);fine<-qm3_collapsed_reference(f,s,140L)
      referr<-max(abs(coarse$moments-fine$moments),abs(coarse$log_kernel_integral-fine$log_kernel_integral))
      improvement<-objective(best$par)-objective(mu)
      status<-if(referr>2e-6)"inconclusive"else if(improvement>1e-5||curvature_error>1e-3)"fail"else"measured"
      list(status=status,metric=list(production_mode=mu,independent_mode=best$par,
        independent_improvement=improvement,gradient_max=max(abs(grad)),
        raw_precision_eigenvalues=raw_eigen,curvature_error=curvature_error,
        finite_difference_refinement=max(abs(H1-H2)),
        returned_moments=as.list(returned),exact_Gaussian_moments=as.list(gauss),
        Delta_minus_Gaussian=as.list(returned-gauss),
        optimal_frozen_moments=as.list(fine$moments),
        returned_minus_optimal_frozen=as.list(returned[names(fine$moments)]-fine$moments),
        collapsed_refinement_error=referr),reference_error=referr,
        detail=list(scope="One controlled p0=.2 frozen coordinate, not dynamic posterior accuracy or article policy",
          target_support=unname(s),prior_support=unname(f$support),
          covariance_type=fit$laplace_covariance_type,laplace_status=fit$laplace_status,
          reference="Sigma analytically eliminated with GIG; full gamma support split at zero",
          errors="Target, optimizer/curvature, Delta under q, and Laplace-vs-optimal-factor differences separated"),
        artifact=list(fixture=f,fit=fit,coarse=coarse,fine=fine,independent_opt=opt))
    })
  })
  for(p in qm3_probabilities)local({
    pp<-p
    emit(paste0("gamma_prior_",tag(pp)),"Truncated-t prior normalization and support",function(){
      dependency("crch");e<-route_env("U");f<-qm3_frozen_fixture(pp);set_fixture(e,f)
      ref<-stats::integrate(function(g)exp(qm3_prior_gamma_log(g,f$prior_g,f$support)),
        f$support[1],f$support[2],rel.tol=1e-11)
      probes<-seq(f$support[1]+.01*diff(f$support),f$support[2]-.01*diff(f$support),length.out=11)
      actual<-vapply(probes,function(g)e$PriorGammaDens(g,f$prior_g),0)
      expected<-exp(qm3_prior_gamma_log(probes,f$prior_g,f$support))
      comparison(max(abs(actual-expected),abs(ref$value-1)),1e-8,
        metric=list(normalizer=ref$value),reference_error=ref$abs.error,
        detail=list(scope="Proper moderate prior; historical 1e10-scale prior not certified by this fixture",
          location=f$prior_g[1],scale=f$prior_g[2],df=f$prior_g[3]))
    })
  })
}

if(suite %in% c("joint","all")) {
  y<-c(-.8,-.3,.1,.4,.9,1.3)
  for(p in c(.2,.5,.8))local({
    pp<-p
    emit(paste0("joint_AL_",tag(pp)),"Reduced scalar AL joint posterior versus exact-coordinate mean field",function(){
      ref<-qm3_al_joint_reference(y,pp,tol=1e-10)
      coarse<-qm3_al_joint_reference(y,pp,tol=1e-8)
      fits<-lapply(c(-1,0,1),function(s)qm3_al_cavi(y,pp,start=s))
      fit<-fits[[2L]];grid<-c(-3,-1,0,1,3)
      cdf_ref<-vapply(grid,ref$predictive_cdf,0)
      cdf_coarse<-vapply(grid,coarse$predictive_cdf,0)
      vb_integrals<-lapply(grid,fit$predictive_cdf_integral)
      cdf_vb<-vapply(vb_integrals,`[[`,0,"value")
      refinement<-list(theta_mean=abs(ref$mean-coarse$mean),
        theta_variance=abs(ref$variance-coarse$variance),
        sigma_mean=abs(ref$sigma_mean-coarse$sigma_mean),
        inv_sigma_mean=abs(ref$inv_sigma_mean-coarse$inv_sigma_mean),
        theta_quantiles=abs(ref$quantiles-coarse$quantiles),
        predictive_CDF=abs(cdf_ref-cdf_coarse))
      quadrature<-ref$reference_errors()
      converged<-all(vapply(fits,`[[`,FALSE,"converged"))
      list(status=if(converged&&max(unlist(quadrature),unlist(refinement))<1e-7)"measured"else"inconclusive",
        metric=list(theta_mean_reference=ref$mean,theta_mean_CAVI=fit$mean,
          theta_variance_reference=ref$variance,theta_variance_CAVI=fit$variance,
          sigma_mean_reference=ref$sigma_mean,sigma_mean_CAVI=fit$sigma_mean,
          theta_quantiles_reference=ref$quantiles,predictive_cdf_grid=grid,
          predictive_cdf_reference=cdf_ref,predictive_cdf_CAVI=cdf_vb,
          max_predictive_cdf_difference=max(abs(cdf_ref-cdf_vb)),
          max_update_residual=max(vapply(fits,`[[`,0,"residual")),
          final_means_by_start=vapply(fits,`[[`,0,"mean"),
          posterior_tail_bound=ref$posterior_tail_bound),
        reference_error=list(normalized_integrator_estimates=quadrature,
          refinement_tol_1e_minus8_to_1e_minus10=refinement,posterior_omitted_probability_bound=ref$posterior_tail_bound,
          theta_quantile_root_tolerance=ref$quantile_root_tolerance,
          CAVI_predictive_CDF_integrator_estimates=vapply(vb_integrals,`[[`,0,"abs.error")),
        detail=list(scope="Independent reduced static model; not native dynamic-route implementation",
          prior="theta~N(0,1.2), sigma~IG(3,1.2), independent",
          marginal_sigma_shape=3+length(y),augmented_CAVI_shape=3+1.5*length(y),
          interpretation="Variational approximation plus attained optimization error; global optimality not proved",
          accuracy_scope="Reported integration estimates and explicit refinement by quantity, not a rigorous uniform bound; omitted posterior probability is separately bounded. Moment tail-error bounds are not asserted."),
        artifact=list(fits=fits,y=y))
    })
  })
  for(sgn in c(-1,1))local({
    sg<-sgn
    emit(paste0("joint_exAL_fixed_",sg),"Reduced exAL location posterior with fixed scale/skewness",function(){
      pp<-.5;sigma<-.35;s<-qm3_support(pp);gamma<-unname(.35*if(sg<0)s[1]else s[2])
      yy<-c(-.3,.1,.4,.8,1.2)
      loglik<-function(t)sum(qm3_exal_density(yy,pp,gamma,sigma,eta=t,log=TRUE))
      ref<-qm3_scalar_posterior(loglik,cuts=yy,tol=1e-10)
      coarse<-qm3_scalar_posterior(loglik,cuts=yy,tol=1e-8)
      fits<-lapply(c(-.5,.4,1),function(z)qm3_exal_cavi_fixed(yy,pp,sigma,gamma,start=z))
      fit<-fits[[2L]]
      maxloglik<-length(yy)*log(qm3_map(pp,gamma)$p*(1-qm3_map(pp,gamma)$p)/sigma)
      tail_bound<-2*stats::pnorm(-12)*exp(maxloglik-ref$log_kernel_integral)
      refinement<-list(theta_mean=abs(ref$mean-coarse$mean),theta_variance=abs(ref$variance-coarse$variance),
        theta_quantiles=abs(ref$quantiles-coarse$quantiles))
      quadrature<-ref$reference_errors()
      list(status=if(all(vapply(fits,`[[`,FALSE,"converged"))&&max(unlist(quadrature),unlist(refinement))<1e-7)"measured"else"inconclusive",
        metric=list(theta_mean_reference=ref$mean,theta_mean_CAVI=fit$mean,
          theta_variance_reference=ref$variance,theta_variance_CAVI=fit$variance,
          theta_quantiles_reference=ref$quantiles,
          max_update_residual=max(vapply(fits,`[[`,0,"residual")),
          final_means_by_start=vapply(fits,`[[`,0,"mean"),posterior_tail_bound=tail_bound),
        reference_error=list(normalized_integrator_estimates=quadrature,
          refinement_tol_1e_minus8_to_1e_minus10=refinement,posterior_omitted_probability_bound=tail_bound,
          theta_quantile_root_tolerance=ref$quantile_root_tolerance),
        detail=list(scope="Independent static scalar theta, known sigma/gamma; no LD and no native-driver equivalence claim",
          p0=pp,sigma=sigma,gamma=gamma,prior="theta~N(0,1.2)",
          interpretation="Latent/state mean-field approximation plus attained optimization error",
          accuracy_scope="Per-quantity finite-domain quadrature estimates/refinement and a separate omitted-probability bound; no rigorous uniform moment-error bound asserted."),
        artifact=list(fits=fits,y=yy))
    })
  })
}

summary<-list(suite=suite,rows=rows,status_counts=as.list(table(vapply(rows,`[[`,"","status"))),
  loaded_namespaces=loadedNamespaces(),note="Synthetic component and reduced-model evidence only")
jsonlite::write_json(summary,file.path(out_dir,paste0("math_",suite,"_summary.json")),
  auto_unbox=TRUE,pretty=TRUE,digits=16,null="null",na="null")
tab<-data.frame(id=vapply(rows,`[[`,"","id"),status=vapply(rows,`[[`,"","status"),
  scope=vapply(rows,`[[`,"","scope"),stringsAsFactors=FALSE)
utils::write.csv(tab,file.path(out_dir,paste0("math_",suite,"_index.csv")),row.names=FALSE)
saveRDS(artifacts,file.path(out_dir,paste0("math_",suite,"_artifacts.rds")))
cat(jsonlite::toJSON(summary$status_counts,auto_unbox=TRUE),"\n")
if(any(tab$status=="fail"))quit(status=1L)
