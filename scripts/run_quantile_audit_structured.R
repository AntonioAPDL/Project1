#!/usr/bin/env Rscript
# Isolated structured scale/skewness candidate. No driver, substantive fit,
# native compilation, article cache, or publication replacement is executed.
av <- commandArgs(TRUE)
cfg <- list(repo_root=getwd(),suite="basic")
i <- 1L
while(i<=length(av)) {
  if(!startsWith(av[i],"--")||i==length(av))stop("Expected --key value")
  cfg[[gsub("-","_",substring(av[i],3L),fixed=TRUE)]] <- av[i+1L]
  i <- i+2L
}
for(pkg in c("jsonlite","digest"))if(!requireNamespace(pkg,quietly=TRUE))stop("Missing package ",pkg)
stopifnot(cfg$suite%in%c("basic","quadrature","attained","stress"))
if(is.null(cfg$output_dir))stop("--output-dir is required")
repo <- normalizePath(cfg$repo_root,mustWork=TRUE)
out <- normalizePath(cfg$output_dir,mustWork=FALSE)
if(file.exists(out)||dir.exists(out))stop("Output must be new")
if(identical(out,repo)||startsWith(out,paste0(repo,"/")))stop("Evidence must be outside the worktree")
dir.create(out,recursive=TRUE)
source(file.path(repo,"R/model_audit/quantile_math_v3.R"))
source(file.path(repo,"R/model_audit/quantile_structured_candidate.R"))
sha <- function(p)digest::digest(file=p,algo="sha256")
rows <- list(); warnings_seen <- character(); active_id <- NULL
summary_path <- file.path(out,paste0("structured_",cfg$suite,"_summary.json"))
record <- function(id,status,scope,metrics=NULL,reference_error=NULL,detail=NULL) {
  r <- list(id=id,status=status,scope=scope,metrics=metrics,reference_error=reference_error,detail=detail)
  rows[[length(rows)+1L]] <<- r
  cat(jsonlite::toJSON(r,auto_unbox=TRUE,digits=16,null="null",na="null"),"\n",
    file=file.path(out,paste0("structured_",cfg$suite,"_evidence.jsonl")),append=TRUE)
  jsonlite::write_json(list(configuration=cfg,rows=rows,warnings=warnings_seen),summary_path,
    auto_unbox=TRUE,pretty=TRUE,null="null",na="null",digits=16)
}
emit <- function(id,scope,fun) {
  active_id <<- id
  tryCatch(withCallingHandlers({
    z <- fun()
    record(id,z$status,scope,z$metrics,z$reference_error,z$detail)
  },warning=function(w){warnings_seen <<- c(warnings_seen,paste(id,conditionMessage(w),sep=": "));invokeRestart("muffleWarning")}),
  error=function(e)record(id,"inconclusive",scope,detail=list(error=conditionMessage(e),call=paste(deparse(conditionCall(e)),collapse=" "))))
}
scaled_error <- function(a,b) {
  a <- as.numeric(a);b <- as.numeric(b)
  if(length(a)!=length(b)||!length(a)||any(!is.finite(c(a,b))))return(Inf)
  max(abs(a-b)/(1+abs(b)))
}
comparison <- function(error,tolerance,metrics=NULL,reference_error=NULL,detail=NULL) {
  list(status=if(is.finite(error)&&error<=tolerance)"pass"else"fail",
    metrics=c(list(maximum_scaled_or_absolute_error=error,tolerance=tolerance),metrics),
    reference_error=reference_error,detail=detail)
}
tag <- function(p)sprintf("p%02d",round(100*p))
legacy_names <- c("E.sigma","E.inv.sigma","E.gam","E.invb.inv.sigma","E.a.invb.inv.sigma",
  "E.a2.invb.inv.sigma","E.c.invb.absgam","E.c.a.invb.absgam","E.c2.invb.absgam2.sigma",
  "E.log.sig","E.log.sig.b","E.prior.sig.gam")
coef_fields <- c(a="E.invb.inv.sigma",b="E.a.invb.inv.sigma",c="E.a2.invb.inv.sigma",
  d="E.c.invb.absgam",e="E.c.a.invb.absgam",f="E.c2.invb.absgam2.sigma")
coefs <- function(x)setNames(vapply(unname(coef_fields),function(n)as.numeric(x[[n]])[1],0),names(coef_fields))
prior_fn <- function(f)function(g)vapply(g,function(z)qm3_prior_gamma_log(z,f$prior_g,f$support),0)
make_stats <- function(f) {
  h <- qsc_make_stats(y=f$y,eta_mean=f$eta,eta_var=pmax(f$eta2-f$eta^2,0),v_mean=f$v,
    inv_v_mean=f$iv,s_mean=f$s,s2_mean=f$s2)
  if(is.null(f$forecast))return(h)
  a <- f$forecast;nh <- nrow(a$y);nm <- ncol(a$y)
  member <- function(x)matrix(rep(as.numeric(x),length.out=nh*nm),nh,nm)
  ff <- qsc_member_stats(ensembles=a$y,eta_mean=a$eta,
    eta_var=pmax(a$eta2-a$eta^2,0),v_mean=member(a$v),inv_v_mean=member(a$iv),
    s_mean=member(a$s),s2_mean=member(a$s2))
  qsc_combine_stats(h,ff)
}
candidate <- function(f,support=f$support,orders=c(16L,32L,64L,128L),tolerance=1e-8) {
  qsc_update(stats=make_stats(f),p0=f$p0,a_sigma=f$prior_s[1],b_sigma=f$prior_s[2],
    log_prior_gamma=prior_fn(f),integration_support=support,prior_support=f$support,
    orders=orders,tolerance=tolerance)
}
legacy <- function(q) {
  x <- qsc_as_legacy(q)
  if(!all(c(legacy_names,"entrop")%in%names(x)))stop("Candidate legacy adapter omits required fields")
  if(any(!is.finite(unlist(x[c(legacy_names,"entrop")]))))stop("Nonfinite candidate adapter fields")
  x
}

# Independent normalized density in u=log(sigma), concentrated around its mode.
# Its integrals use no candidate function, Bessel evaluation, or IG moment API.
sigma_reference <- function(nu,chi,psi,width=36,tolerance=1e-11) {
  stopifnot(is.finite(nu),nu<0,is.finite(chi),chi>0,is.finite(psi),psi>=0)
  alpha <- -nu;beta <- chi/2;delta <- psi/2
  mode_sigma <- if(delta==0)beta/alpha else 2*beta/(alpha+sqrt(alpha^2+4*beta*delta))
  u0 <- log(mode_sigma);b0 <- beta/mode_sigma;d0 <- delta*mode_sigma
  sd <- 1/sqrt(b0+d0)
  lk <- function(t) {
    h <- sd*t
    -b0*(expm1(-h)+h)-d0*(expm1(h)-h)
  }
  integral <- function(fn)stats::integrate(function(t)fn(t)*exp(lk(t)),
    -width,width,rel.tol=tolerance,abs.tol=1e-13,subdivisions=1000L)
  den <- integral(function(t)rep(1,length(t)))
  it <- integral(identity);il <- integral(lk)
  m1 <- integral(function(t)exp(u0+sd*t));mi <- integral(function(t)exp(-u0-sd*t))
  m2 <- integral(function(t)exp(2*(u0+sd*t)))
  elog <- u0+sd*it$value/den$value
  log_mass <- -alpha*u0-b0-d0+log(sd)+log(den$value)
  entropy <- log(sd)+log(den$value)-il$value/den$value+elog
  list(log_mass=log_mass,E_sigma=m1$value/den$value,E_inv_sigma=mi$value/den$value,
    E_sigma2=m2$value/den$value,E_log_sigma=elog,entropy=entropy,
    numerical_error=max(den$abs.error,it$abs.error,il$abs.error,m1$abs.error,mi$abs.error,m2$abs.error)/den$value,
    mode_log_scale=u0,standardization_sd=sd,width=width)
}
conditional_values <- function(x)unlist(x[c("log_mass","E_sigma","E_inv_sigma","E_sigma2","E_log_sigma","entropy")])

# Independent gamma reference uses point coefficients and direct log-scale
# integrals. Equal positive quadrature weights are shared by every moment.
gamma_reference <- function(f,support=f$support,n=64L) {
  edges <- sort(unique(c(support,0)));edges <- edges[edges>=support[1]&edges<=support[2]]
  quadrature <- lapply(seq_len(length(edges)-1L),function(j)qm3_legendre(n,edges[j],edges[j+1L]))
  gamma <- unlist(lapply(quadrature,`[[`,"x"));qw <- unlist(lapply(quadrature,`[[`,"w"))
  lw <- numeric(length(gamma));table <- vector("list",length(gamma));conditional_errors <- numeric(length(gamma))
  for(j in seq_along(gamma)) {
    g <- gamma[j];t <- qm3_frozen_stats(f,g);z <- qm3_map(f$p0,g)
    cr <- sigma_reference(-t$alpha,2*t$beta,2*t$delta,width=36)
    pg <- qm3_prior_gamma_log(g,f$prior_g,f$support)
    lw[j] <- pg-t$N/2*log(t$B)+t$h+cr$log_mass
    table[[j]] <- c(E.sigma=cr$E_sigma,E.inv.sigma=cr$E_inv_sigma,E.gam=g,
      E.invb.inv.sigma=cr$E_inv_sigma/z$B,E.a.invb.inv.sigma=z$A*cr$E_inv_sigma/z$B,
      E.a2.invb.inv.sigma=z$A^2*cr$E_inv_sigma/z$B,E.c.invb.absgam=z$k/z$B,
      E.c.a.invb.absgam=z$A*z$k/z$B,E.c2.invb.absgam2.sigma=cr$E_sigma*z$k^2/z$B,
      E.log.sig=cr$E_log_sigma,E.log.sig.b=cr$E_log_sigma+log(z$B),
      E.prior.sig.gam=pg+f$prior_s[1]*log(f$prior_s[2])-lgamma(f$prior_s[1])-
        (f$prior_s[1]+1)*cr$E_log_sigma-f$prior_s[2]*cr$E_inv_sigma,
      conditional_entropy=cr$entropy,inv_B=1/z$B)
    conditional_errors[j] <- cr$numerical_error
  }
  anchor <- max(lw);raw <- qw*exp(lw-anchor);weights <- raw/sum(raw)
  mat <- do.call(cbind,table);moments <- as.numeric(mat%*%weights);names(moments) <- rownames(mat)
  logz <- anchor+log(sum(raw));entropy <- logz-sum(weights*lw)+moments[["conditional_entropy"]]
  list(moments=moments[legacy_names],entropy=entropy,log_normalizer=logz,gamma=gamma,weights=weights,
    quadrature_weights=qw,log_native_gamma_kernel=lw,conditional_table=mat,
    inverse_scale_times_inverse_B_product=moments[["E.inv.sigma"]]*moments[["inv_B"]],
    maximum_conditional_integrator_estimate=max(conditional_errors))
}
candidate_grid <- function(q) {
  g <- q$grid
  if(!is.data.frame(g))stop("Candidate grid must be a data frame")
  if(!all(c("gamma","weight")%in%names(g)))stop("Candidate grid requires gamma/weight columns")
  g
}

emit("structured.manifest","Pinned local reference/candidate identities and scope",function() {
  paths <- c(unname(qm3_routes),"R/model_audit/quantile_math_v3.R","R/model_audit/quantile_structured_candidate.R",
    "scripts/run_quantile_audit_structured.R","docs/model_audit/quantile_theory.tex")
  attachment <- "/home/jaguir26/.codex/attachments/ac4b7c4b-abf5-421a-940c-f75c9f072ea7/Pasted text.txt"
  comparison(0,0,metrics=list(source_sha256=as.list(setNames(vapply(file.path(repo,paths),sha,""),paths)),
    attachment_sha256=if(file.exists(attachment))sha(attachment)else"not_local",
    external_reference_commits=c("ce54c280153723f97a2ad46dce33cedefbd8a505","1b249255018715dd3bdc3c95389c80702d26c8c9")),
    detail="External references were consulted before authoring; runtime requires only the local independent qm3 reference and candidate. No full fitter, installed structured package selector, real data, or article outputs are used.")
})

basic_suite <- function() {
  environments <- list()
  for(route in names(qm3_routes))for(p in qm3_probabilities)for(members in if(route=="U")FALSE else c(FALSE,TRUE))local({
    rt <- route;pp <- p;ff <- members
    emit(paste("structured.kernel",rt,tag(pp),if(ff)"members"else"history",sep="."),
      "Candidate original-v kernel versus actual lexically extracted transformed target",function() {
      if(is.null(environments[[rt]]))environments[[rt]] <<- qm3_route_environment(repo,rt,TRUE)
      e <- environments[[rt]];f <- qm3_frozen_fixture(pp,ff)
      e$p0 <- pp;e$L <- f$support[1];e$U <- f$support[2]
      e$LL <- min(e$L+.01,0);e$UU <- max(e$U-.01,0)
      support <- if(rt=="U")c(e$LL,e$UU)else f$support
      actual <- qm3_capture_target(e$update_gamma_sigma,qm3_update_args(f,rt),rt)
      center <- c(log(f$sigma),qm3_gamma_inverse(f$g,support,rt))
      probes <- rbind(center,center+c(.17,.13),center-c(.11,.19))
      candidates <- refs <- numeric(nrow(probes))
      for(j in seq_len(nrow(probes))) {
        u <- probes[j,1];x <- probes[j,2];gam <- qm3_gamma_transform(x,support,rt)
        candidates[j] <- qsc_joint_log_kernel(sigma=exp(u),gamma=gam,stats=make_stats(f),p0=pp,
          a_sigma=f$prior_s[1],b_sigma=f$prior_s[2],log_prior_gamma=prior_fn(f),integration_support=support)+
          qm3_log_jacobian(u,x,support,rt,omit_width=rt=="U")
        refs[j] <- actual(u,x)
      }
      comparison(max(abs(candidates-refs)),3e-8,metrics=list(candidate=candidates,actual=refs,
        N=length(qm3_flatten_fixture(f)$y),source=attr(e,"source_file"),source_md5=attr(e,"source_md5")),
        reference_error=2e-11,detail=list(lexical_target=attr(actual,"capture_scope"),measure="Native dσ dγ plus exactly one actual coordinate Jacobian; U fixed omitted-width convention retained"))
    })
  })
  for(alpha in c(3.5,12,72))local({aa <- alpha
    emit(paste0("structured.IG_limit.alpha",aa),"Exact psi=0 inverse-gamma limit",function() {
      beta <- .7*aa;q <- qsc_gig(-aa,2*beta,0)
      expected <- c(log_mass=lgamma(aa)-aa*log(beta),E_sigma=beta/(aa-1),E_inv_sigma=aa/beta,
        E_sigma2=beta^2/((aa-1)*(aa-2)),E_log_sigma=log(beta)-digamma(aa),
        entropy=aa+log(beta)+lgamma(aa)-(aa+1)*digamma(aa))
      fine <- sigma_reference(-aa,2*beta,0,40);coarse <- sigma_reference(-aa,2*beta,0,30)
      re <- max(abs(conditional_values(fine)-conditional_values(coarse)))
      er <- max(scaled_error(conditional_values(q),expected),scaled_error(conditional_values(fine),expected))
      ans <- comparison(er,2e-8,list(candidate=as.list(conditional_values(q)),closed_form=as.list(expected),backend=q$backend),
        list(logscale_width_refinement=re,refinement_tolerance=1e-9,integrator_estimate=fine$numerical_error),
        "No gamma differential entropy or continuous gamma-prior density is attached to an AL point mass.")
      if(!is.finite(re)||re>1e-9)ans$status <- "inconclusive"
      ans
    })
  })
  for(N in c(48L,1000L,13000L))for(sign in c(-1L,0L,1L))local({nn <- N;sg <- sign
    emit(paste("structured.high_order",nn,sg,sep="."),"Aggregated synthetic high-order conditional versus independent log-scale integration",function() {
      p <- .2;sup <- qm3_support(p);gam <- if(sg<0).25*sup[1]else if(sg>0).25*sup[2]else 0
      stats <- qsc_make_stats(y=.7,eta_mean=.2,eta_var=.08,v_mean=.3,inv_v_mean=4,s_mean=.7,s2_mean=.65,weights=nn)
      t <- qsc_terms(gamma=gam,stats=stats,p0=p,a_sigma=3,b_sigma=1,
        log_prior_gamma=function(g)rep(-log(diff(sup)),length(g)))
      z <- qm3_map(p,gam)
      expected_nu <- -(3+1.5*nn)
      expected_chi <- 2+.6*nn+(1.32*nn-z$A*nn+.3*z$A^2*nn)/z$B
      expected_psi <- z$k^2*2.6*nn/z$B
      term_error <- scaled_error(c(t$nu,t$chi,t$psi),c(expected_nu,expected_chi,expected_psi))
      q <- qsc_gig(t$nu,t$chi,t$psi)
      fine <- sigma_reference(t$nu,t$chi,t$psi,40);coarse <- sigma_reference(t$nu,t$chi,t$psi,30)
      er <- max(term_error,scaled_error(conditional_values(q),conditional_values(fine)))
      re <- scaled_error(conditional_values(fine),conditional_values(coarse))
      ans <- comparison(er,2e-7,list(N=nn,gamma=gam,nu=t$nu,chi=t$chi,psi=t$psi,backend=q$backend,
        used_fallback=q$used_fallback,candidate=as.list(conditional_values(q)),reference=as.list(conditional_values(fine))),
        list(width_refinement=re,refinement_tolerance=1e-9,integrator_estimate=fine$numerical_error),
        "N is a weight on one declared synthetic sufficient-statistic row, not a 13,000-row model fit; scaling Bessel's argument alone does not protect against large order.")
      if(!is.finite(re)||re>1e-9)ans$status <- "inconclusive"
      ans
    })
  })
  emit("structured.positive_psi_not_IG","Positive tiny psi remains a proper tilted GIG conditional",function() {
    a <- qsc_gig(-4.5,5,0);b <- qsc_gig(-4.5,5,1e-10);r <- sigma_reference(-4.5,5,1e-10,40)
    same_backend <- identical(a$backend,b$backend)
    explicit_positive <- identical(as.numeric(b$parameters[["psi"]]),1e-10)&&
      !identical(b$backend,"exact_inverse_gamma")
    er <- scaled_error(conditional_values(b),conditional_values(r))
    list(status=if(explicit_positive&&er<2e-8)"pass"else"fail",metrics=list(error=er,
      zero_backend=a$backend,positive_backend=b$backend,backend_identical=same_backend,
      positive_psi_not_reported_as_IG_limit=explicit_positive,psi=1e-10),reference_error=r$numerical_error,
      detail="Numerical closeness to IG is expected at tiny positive psi; the implementation must not silently declare psi exactly zero.")
  })
  emit("structured.low_shape_shifted_power_tails","Tiny positive psi: separately centered numerator tails versus independent Bessel normalizer ratios",function() {
    nu <- -.6;chi <- 2;psi <- 1e-80;powers <- c(-1,1,2)
    # All four Bessel orders are finite in this deliberately low-shape case.
    # This oracle uses no candidate centering, integration window, or IG limit.
    independent_mass <- function(order,scaled=TRUE) {
      arg <- sqrt(chi)*sqrt(psi)
      val <- base::besselK(arg,nu=abs(order),expon.scaled=scaled)
      if(!is.finite(val)||val<=0)stop("Independent Bessel normalizer is not finite")
      log(2)+order*(log(chi)-log(psi))/2+log(val)-if(scaled)arg else 0
    }
    lm <- independent_mass(nu)
    expected <- vapply(powers,function(r)exp(independent_mass(nu+r)-lm),0)
    alt <- vapply(powers,function(r)exp(independent_mass(nu+r,FALSE)-independent_mass(nu,FALSE)),0)
    centered <- qsc_gig_centered(nu,chi,psi,rel.tol=1e-10,powers=powers)
    q <- qsc_gig(nu,chi,psi,rel.tol=1e-10)
    actual <- c(q$E_inv_sigma,q$E_sigma,q$E_sigma2)
    er <- max(scaled_error(centered$powers,expected),scaled_error(actual,expected),
      abs(centered$log_mass-lm),abs(q$log_mass-lm))
    re <- max(scaled_error(expected,alt),abs(lm-independent_mass(nu,FALSE)))
    separately_centered <- length(centered$tilted_integrals)==length(powers)&&
      all(vapply(centered$tilted_integrals,function(z)is.finite(z$log_mass),FALSE))
    list(status=if(!is.finite(re)||re>1e-9)"inconclusive"else if(er<2e-7&&separately_centered)"pass"else"fail",
      metrics=list(maximum_scaled_or_absolute_error=er,tolerance=2e-7,nu=nu,chi=chi,psi=psi,
        expected_powers=setNames(expected,as.character(powers)),centered_powers=centered$powers,
        full_helper_powers=setNames(actual,as.character(powers)),separately_centered_tilted_masses=separately_centered,
        base_log_sigma_mode=centered$log_sigma_mode,
        tilted_log_sigma_modes=vapply(centered$tilted_integrals,`[[`,0,"log_sigma_mode")),
      reference_error=list(scaled_vs_unscaled_Bessel_refinement=re,refinement_tolerance=1e-9),
      detail="Only log mass and powers are tested here. Positive tilted orders place numerator mass far beyond the base-density mode; a base-window moment oracle would share the truncation defect this test is designed to detect.")
  })
  emit("structured.measure_negative_controls","Missing or duplicate transformation Jacobians must be detected",function() {
    f <- qm3_frozen_fixture(.2);st <- make_stats(f);u <- log(.7);x <- .4;sup <- f$support
    gamma <- qm3_gamma_transform(x,sup,"drop")
    kernel <- qsc_joint_log_kernel(exp(u),gamma,st,.2,f$prior_s[1],f$prior_s[2],prior_fn(f),sup)
    expected <- qm3_frozen_target(u,x,f,sup,"drop");jac <- qm3_log_jacobian(u,x,sup,"drop")
    good <- abs(kernel+jac-expected);missing <- abs(kernel-expected);double <- abs(kernel+2*jac-expected)
    list(status=if(good<1e-9&&missing>1e-3&&double>1e-3)"pass"else"fail",
      metrics=list(correct_error=good,missing_Jacobian_error=missing,duplicate_Jacobian_error=double,jacobian=jac),
      reference_error=1e-12,detail="This is a deliberate negative control, not evidence that a bad measure was used by the candidate.")
  })
  emit("structured.aggregate_PSD_negative_control","Reject incoherent aggregated sufficient statistics before quadrature",function() {
    good <- make_stats(qm3_frozen_fixture(.2));accepted <- qsc_validate_stats(good)
    bad <- good;bad$sum_r <- 100*sqrt(bad$sum_r2_inv*bad$sum_v)
    err <- tryCatch({qsc_validate_stats(bad);NULL},error=function(e)conditionMessage(e))
    rejected <- !is.null(err)&&grepl("coher|positive|semidefinite|Gram|PSD",err,ignore.case=TRUE)
    list(status=if(is.list(accepted)&&rejected)"pass"else"fail",
      metrics=list(valid_statistics_accepted=is.list(accepted),incoherent_statistics_rejected=rejected,error=err,
        violating_cross_moment=bad$sum_r,maximum_Cauchy_bound=sqrt(bad$sum_r2_inv*bad$sum_v)),
      reference_error=0,detail="The deliberately impossible aggregate violates the 2-by-2 residual/v moment minor; no density computation or silent projection is permitted.")
  })
  emit("structured.unconverged_adapter_guard","Unconverged factor adaptation requires an explicit labeled exploratory override",function() {
    mock <- structure(list(authority=qsc_authority(),converged=FALSE,
      moments=setNames(as.list(rep(1,length(legacy_names))),legacy_names),entropy=0,
      factorization="structured_qgamma_qsigma_given_gamma",grid=data.frame(gamma=0,weight=1),
      integration_support=c(-1,1),prior_support=c(-1,1),log_normalizer=0),
      class=c("qsc_audit_structured_factor","list"))
    failure <- tryCatch({qsc_as_legacy(mock);NULL},error=function(e)conditionMessage(e))
    explicit <- qsc_as_legacy(mock,allow_inconclusive=TRUE)
    bad_flag <- tryCatch({qsc_as_legacy(mock,allow_inconclusive="TRUE");NULL},error=function(e)conditionMessage(e))
    ok <- !is.null(failure)&&grepl("[Uu]nconverged",failure)&&!is.null(bad_flag)&&
      identical(explicit$quadrature_converged,FALSE)&&identical(explicit$exploratory_override,TRUE)&&
      identical(explicit$adapter_status,"exploratory_inconclusive_override")&&
      !any(c("Hess.LD","Sigma.LD","E.theta")%in%names(explicit))
    list(status=if(ok)"pass"else"fail",metrics=list(default_rejection=failure,
      nonlogical_flag_rejection=bad_flag,override_status=explicit$adapter_status,
      override_still_unconverged=!isTRUE(explicit$quadrature_converged)),reference_error=0,
      detail="A tagged control-object fixture tests the adapter's authorization flag only; it is not asserted to be an integrated structured density or a posterior factor.")
  })
}

# Combined large-order and near-boundary stress: six conditional factors only.
# N is an aggregate weight, never a full-data fit or gamma quadrature campaign.
stress_suite <- function() {
  for(p in c(.05,.50,.95))for(branch in c("negative","positive"))local({pp<-p;br<-branch
    emit(paste("structured.stress",tag(pp),br,sep="."),
      "Near-boundary skewness with N=13000 aggregated synthetic conditional; independent log-scale reference",function() {
      nn <- 13000L;sup <- qm3_support(pp)
      gam <- .99*sup[if(br=="negative")1L else 2L]
      stats <- qsc_make_stats(y=.7,eta_mean=.2,eta_var=.08,v_mean=.3,
        inv_v_mean=4,s_mean=.7,s2_mean=.65,weights=nn)
      t <- qsc_terms(gamma=gam,stats=stats,p0=pp,a_sigma=3,b_sigma=1,
        log_prior_gamma=function(g)rep(-log(diff(sup)),length(g)))
      z <- qm3_map(pp,gam)
      expected_nu <- -(3+1.5*nn)
      expected_chi <- 2+.6*nn+(1.32*nn-z$A*nn+.3*z$A^2*nn)/z$B
      expected_psi <- z$k^2*2.6*nn/z$B
      term_error <- scaled_error(c(t$nu,t$chi,t$psi),c(expected_nu,expected_chi,expected_psi))
      q <- qsc_gig(t$nu,t$chi,t$psi)
      fine <- sigma_reference(t$nu,t$chi,t$psi,40)
      coarse <- sigma_reference(t$nu,t$chi,t$psi,30)
      re <- scaled_error(conditional_values(fine),conditional_values(coarse))
      er <- max(term_error,scaled_error(conditional_values(q),conditional_values(fine)))
      ans <- comparison(er,2e-7,metrics=list(N=nn,p0=pp,branch=br,gamma=gam,
        declared_support=sup,relative_boundary_position=.99,nu=t$nu,chi=t$chi,psi=t$psi,
        independently_reconstructed_parameters=c(nu=expected_nu,chi=expected_chi,psi=expected_psi),
        backend=q$backend,used_fallback=q$used_fallback,
        candidate=as.list(conditional_values(q)),reference=as.list(conditional_values(fine))),
        reference_error=list(width_refinement=re,refinement_tolerance=1e-9,
          integrator_estimate=fine$numerical_error),
        detail="All six native-scale conditional moments/entropy/log-mass are checked at each extreme. This does not test gamma integration, a full-history fit, or predictive tail calibration.")
      if(!is.finite(re)||re>1e-9)ans$status <- "inconclusive"
      ans
    })
  })
}

quadrature_suite <- function() {
  factors <- list()
  for(p in qm3_probabilities)local({pp <- p
    emit(paste0("structured.quadrature.",tag(pp)),"Positive split-branch weights and refinement versus independent collapsed reference",function() {
      f <- qm3_frozen_fixture(pp);q <- candidate(f);x <- legacy(q);g <- candidate_grid(q)
      r1 <- qm3_collapsed_reference(f,f$support,120L);r2 <- qm3_collapsed_reference(f,f$support,200L)
      target <- unname(r2$moments);actual <- c(x$E.sigma,x$E.inv.sigma,x$E.gam)
      er <- max(scaled_error(actual,target),scaled_error(q$log_normalizer,r2$log_kernel_integral))
      weights_valid <- all(is.finite(g$weight))&&all(g$weight>=0)&&all(g$quadrature_weight>0)&&abs(sum(g$weight)-1)<1e-12&&
        any(g$gamma<0)&&any(g$gamma>0)
      rawvar <- sum(g$weight*g$E_sigma2)-as.numeric(x$E.sigma)^2
      vd <- q$variance_diagnostics
      variance_valid <- is.list(vd)&&is.finite(vd$raw_sigma_variance)&&
        abs(vd$raw_sigma_variance-rawvar)<1e-9*(1+abs(rawvar))&&
        vd$raw_sigma_variance>=-vd$roundoff_tolerance&&
        abs(as.numeric(x$V.sigma)-max(0,rawvar))<1e-9*(1+abs(rawvar))
      factors[[tag(pp)]] <<- list(fixture=f,factor=q)
      saveRDS(list(fixture=f,candidate=q,reference_coarse=r1,reference_fine=r2),file.path(out,paste0("factor_",tag(pp),".rds")))
      re <- max(scaled_error(r1$moments,r2$moments),scaled_error(r1$log_kernel_integral,r2$log_kernel_integral))
      list(status=if(!weights_valid||!variance_valid)"fail"else if(!isTRUE(q$converged)||!is.finite(re)||re>1e-9)"inconclusive"else if(er<2e-7)"pass"else"fail",
        metrics=list(error=er,tolerance=2e-7,weights_valid=weights_valid,branch_mass=q$branch_mass,
          variance_diagnostics_valid=variance_valid,independent_grid_raw_scale_variance=rawvar,
          candidate_moments=actual,reference_moments=target,diagnostics=q$diagnostics),
        reference_error=list(collapsed_refinement=re,refinement_tolerance=1e-9),
        detail="All seven target probabilities; the collapsed reference uses separate sufficient-statistic/Bessel code, not the candidate's gamma integration.")
    })
  })
  for(p in c(.2,.8))local({pp <- p
    emit(paste0("structured.coupled_reference.",tag(pp)),"Coupled coefficients, prior expectation and joint entropy against direct log-scale/gamma integration",function() {
      f <- qm3_frozen_fixture(pp,TRUE);q <- candidate(f);x <- legacy(q)
      r1 <- gamma_reference(f,n=80L);r2 <- gamma_reference(f,n=140L)
      actual <- unlist(x[legacy_names]);target <- r2$moments
      er <- max(scaled_error(actual,target),scaled_error(x$entrop,r2$entropy),scaled_error(q$log_normalizer,r2$log_normalizer))
      re <- max(scaled_error(r1$moments,r2$moments),scaled_error(r1$entropy,r2$entropy))
      c <- coefs(x);ev <- eigen(qm3_gram(c),symmetric=TRUE,only.values=TRUE)$values
      # Deliberately remove the gamma-dependent scale mass from the independent
      # normalized weights; its effects cannot be repaired by normalization alone.
      bare <- vapply(r2$gamma,function(g){t<-qm3_frozen_stats(f,g);qm3_prior_gamma_log(g,f$prior_g,f$support)-t$N/2*log(t$B)+t$h},0)
      barew <- r2$quadrature_weights*exp(bare-max(bare));barew <- barew/sum(barew)
      removed_mass_difference <- sum(abs(barew-r2$weights))/2
      coupled_difference <- abs(target[["E.invb.inv.sigma"]]-r2$inverse_scale_times_inverse_B_product)
      saveRDS(list(fixture=f,candidate=q,independent_reference=r2,missing_scale_mass_weights=barew),
        file.path(out,paste0("coupled_reference_",tag(pp),".rds")))
      list(status=if(!is.finite(re)||re>1e-9)"inconclusive"else if(er<2e-7&&min(ev)>=-1e-10&&removed_mass_difference>1e-4&&coupled_difference>1e-8)"pass"else"fail",
        metrics=list(maximum_scaled_error=er,tolerance=2e-7,minimum_Gram_eigenvalue=min(ev),
          entropy_candidate=x$entrop,entropy_reference=r2$entropy,
          missing_gamma_dependent_mass_total_variation=removed_mass_difference,
          coupled_minus_product_absolute_difference=coupled_difference),
        reference_error=list(gamma_refinement=re,refinement_tolerance=1e-9,maximum_conditional_integrator_estimate=r2$maximum_conditional_integrator_estimate),
        detail="Independent native-measure joint entropy is H(gamma)+E[H(sigma|gamma)]; deleting Z_sigma or factorizing mixed expectations is a deliberate negative control.")
    })
  })
  consumption_suite()
}

# Selected caller expressions, copied from their explicit lexical owner. These
# assignments receive the legacy adapter only in an isolated environment.
assignment_lhs <- function(x)if(is.call(x)&&length(x)>=3L&&is.symbol(x[[1]])&&
  as.character(x[[1]])%in%c("<-","="))paste(deparse(x[[2]],width.cutoff=500),collapse="")else""
collect_assignments <- function(x,targets) {
  ans <- list()
  walk <- function(z) {
    if(!(is.call(z)||is.expression(z)))return()
    if(is.call(z)&&identical(z[[1]],as.name("function")))return()
    if(assignment_lhs(z)%in%targets)ans[[length(ans)+1L]] <<- z
    for(k in seq_along(z)) {
      if(identical(z[[k]],quote(expr=)))next
      if(k>1L||is.expression(z))walk(z[[k]])
    }
  }
  walk(x);ans
}
caller_expressions <- function(route,branch) {
  owner <- qm3_top_function(file.path(repo,qm3_routes[[route]]),"objective_deltas",new.env(parent=baseenv()))
  body <- as.list(body(owner))[-1L]
  if(branch=="main") {
    loops <- Filter(function(x)is.call(x)&&identical(x[[1]],as.name("while"))&&grepl("FLAG",paste(deparse(x[[2]]),collapse=""),fixed=TRUE),body)
    if(length(loops)!=1L)stop("Ambiguous main caller owner")
    ans <- collect_assignments(loops[[1]],c("FFF_j","QQQ_j"))
  } else {
    defs <- Filter(function(x)qm3_assignment(x,"disc_w_materialize_theta_payload"),body)
    if(length(defs)!=1L)stop("Ambiguous initial seed caller owner")
    ans <- collect_assignments(defs[[1]][[3]][[3]],c("FFF_list_seed[[j]]","QQQ_list_seed[[j]]"))
  }
  if(length(ans)!=2L)stop("Expected two pseudodata expressions")
  ans
}
consumption_suite <- function() {
  f <- qm3_frozen_fixture(.2)
  q <- lapply(c(.65,1,1.5),function(mult){z<-f;z$prior_s[2]<-z$prior_s[2]*mult;candidate(z)})
  adapted <- lapply(q,legacy)
  combined <- setNames(lapply(legacy_names,function(n)matrix(vapply(adapted,function(x)as.numeric(x[[n]]),0))),legacy_names)
  combined$entrop <- matrix(vapply(adapted,function(x)as.numeric(x$entrop),0))
  for(route in names(qm3_routes))local({rt <- route
    emit(paste0("structured.actual_latent_consumption.",rt),"Candidate legacy fields consumed by actual extracted TN/GIG functions",function() {
      e <- qm3_route_environment(repo,rt);e$p0 <- .2;e$L <- f$support[1];e$U <- f$support[2]
      x <- adapted[[2]];before <- x;c <- coefs(x)
      ta <- list(y=c(-.3,.8),exps=c(-.1,.3),inv.uts=c(2,4),c2.invb.absgam2.sigma=c[["f"]],
        c.invb.absgam=c[["d"]],c.a.invb.absgam=c[["e"]])
      if(rt!="U")ta$TTT <- 2L
      tn <- do.call(e$update_sts,ta)
      tref <- lapply(seq_len(2),function(j)qm3_tn_integrals(tn$sts.mu[j],tn$sts.sig2[j]))
      ua <- list(y=c(.7,-.1),exps=c(.2,-.2),exps2=c(.12,.09),sts=c(.7,.8),sts2=c(.65,.8),
        inv.sigma=x$E.inv.sigma,a2.invb.inv.sigma=c[["c"]],invb.inv.sigma=c[["a"]],
        c.invb.absgam=c[["d"]],c2.invb.absgam2.sigma=c[["f"]])
      uu <- do.call(e$update_uts,ua);psi <- rep_len(as.numeric(uu$uts.psi),length(uu$uts.chi))
      uref <- lapply(seq_along(psi),function(j)qm3_gig_integrals(.5,uu$uts.chi[j],psi[j]))
      er <- max(abs(tn$E.sts-vapply(tref,`[[`,0,"mean")),abs(tn$E.sts2-vapply(tref,`[[`,0,"second")),
        abs(uu$E.uts-vapply(uref,`[[`,0,"mean")),abs(uu$E.inv.uts-vapply(uref,`[[`,0,"inverse")))
      unchanged <- identical(x,before)&&identical(unlist(x[c(legacy_names,"entrop")]),unlist(adapted[[2]][c(legacy_names,"entrop")]))
      list(status=if(er<2e-6&&unchanged)"pass"else"fail",metrics=list(error=er,adapter_moments_prior_entropy_preserved=unchanged,
        absent_Gaussian_seed_fields=!any(c("Hess.LD","Sigma.LD","E.theta")%in%names(x))),
        reference_error=max(vapply(tref,`[[`,0,"reference_error"),vapply(uref,`[[`,0,"reference_error")),
        detail="Structured fields reach selected downstream functions without Gaussian-Delta overwrite inside this isolated adapter. This does not wire the production driver or its sampling/objective contracts.")
    })
  })
  for(route in c("drop","keep"))for(branch in c("main","seed"))local({rt <- route;br <- branch
    emit(paste("structured.actual_asymmetric_caller",rt,br,sep="."),"Actual member pseudodata caller consumes structured source row j+1",function() {
      expressions <- caller_expressions(rt,br);e <- new.env(parent=baseenv());e$new.gamsig.out <- combined
      ss <- list(matrix(seq(.3,.9,length.out=12),4,3),matrix(seq(.4,1,length.out=4),2,2))
      iv <- list(matrix(seq(2,5,length.out=12),4,3),matrix(seq(3,7,length.out=4),2,2))
      e$new.sts.out_f <- list(E.sts=ss);e$new.uts.out_f <- list(E.inv.uts=iv)
      e$FFF_list_seed <- e$QQQ_list_seed <- vector("list",2);err <- numeric(2)
      for(j in 1:2) {
        e$j <- j;for(expr in expressions)eval(expr,e)
        actualf <- if(br=="main")e$FFF_j else e$FFF_list_seed[[j]]
        actualq <- if(br=="main")e$QQQ_j else e$QQQ_list_seed[[j]]
        c <- coefs(adapted[[j+1L]]);expectedf <- (c[["d"]]*ss[[j]]*iv[[j]]+c[["b"]])/(c[["a"]]*iv[[j]])
        expectedq <- 1/(c[["a"]]*iv[[j]])
        err[j] <- max(abs(actualf-expectedf),abs(actualq-expectedq))
      }
      comparison(max(err),2e-10,list(by_forecast_source=err,lexical_owner=if(br=="main")"objective_deltas/main while"else"objective_deltas/disc_w_materialize_theta_payload",
        selected_expressions=vapply(expressions,function(z)paste(deparse(z,width.cutoff=500),collapse="\n"),"")),
        1e-12,"Three different structured blocks make source-row swaps observable; no entire fitter is evaluated.")
    })
  })
}

attained_suite <- function() {
  if(is.null(cfg$runtime))stop("attained requires --runtime with declared synthetic audit captures")
  runtime <- normalizePath(cfg$runtime,mustWork=TRUE)
  for(route in names(qm3_routes)) {
    base <- paste0("integration_",route,"_exal_policy_sample")
    final <- file.path(runtime,"integration",paste0(base,"_final"));generic <- file.path(runtime,"integration",base)
    fitdir <- if(dir.exists(final))final else generic
    rp <- file.path(fitdir,"loop_exit.rds");mp <- file.path(fitdir,"adapter_manifest.json")
    if(!file.exists(rp)||!file.exists(mp)) {
      record(paste0("structured.attained.",route,".capture"),"inconclusive","Declared synthetic attained-capture source",detail=list(expected=c(rp,mp)));next
    }
    cap <- readRDS(rp);man <- jsonlite::read_json(mp,simplifyVector=TRUE)
    source_path <- file.path(repo,qm3_routes[[route]])
    if(!identical(man$original_sha256,sha(source_path))) {
      record(paste0("structured.attained.",route,".identity"),"inconclusive","Actual current-source identity",
        list(capture=rp,capture_sha256=sha(rp),recorded_source_sha256=man$original_sha256,current_source_sha256=sha(source_path)));next
    }
    val <- function(n,default=NULL)if(!is.null(cap[[n]]))cap[[n]]else if(!is.null(cap$local_scope[[n]]))cap$local_scope[[n]]else default
    state <- val("new.theta.out");gs <- val("new.gamsig.out");us <- val("new.uts.out");ss <- val("new.sts.out")
    yy <- val("y");if(is.data.frame(yy))yy <- as.matrix(yy)
    if(is.null(yy))stop("Captured synthetic observations are required; no implicit real-data fallback")
    TT <- as.integer(val("TT_sub",val("TT")));J <- as.integer(val("J"));p0 <- as.numeric(val("p0",.5))
    if(TT!=48L||p0!=.5)stop("Only the declared 48-row synthetic median captures are accepted")
    ens <- val("ensembles");uf <- val("new.uts.out_f");sf <- val("new.sts.out_f")
    pri_s <- val("PriorSigma");pri_g <- val("PriorGamma")
    support <- c(as.numeric(val("L")),as.numeric(val("U")))
    declared_bounds <- if(route=="U")c(as.numeric(val("LL")),as.numeric(val("UU")))else support
    native_bounds <- qsc_native_support(p0)
    bounds <- c(max(declared_bounds[1],native_bounds[1]),min(declared_bounds[2],native_bounds[2]))
    captures <- cap$scale_factor_captures;captures <- captures[startsWith(names(captures),"loop/")]
    for(j in seq_len(J+1L))local({rt <- route;src <- j
      emit(paste("structured.attained",rt,paste0("source",src),sep="."),
        "Structured frozen block versus attained Gaussian factor and Delta moments; no refit",function() {
        f <- list(y=as.numeric(yy[src,seq_len(TT)]),eta=as.numeric(state$exps[src,seq_len(TT)]),
          eta2=as.numeric(state$exps2[src,seq_len(TT)]),v=as.numeric(us$E.uts[src,]),iv=as.numeric(us$E.inv.uts[src,]),
          s=as.numeric(ss$E.sts[src,]),s2=as.numeric(ss$E.sts2[src,]),p0=p0,
          prior_s=as.numeric(pri_s[src,]),prior_g=as.numeric(pri_g[src,]),support=support)
        if(rt!="U"&&src>1L) {
          a <- ens[[src-1L]];if(is.data.frame(a))a <- as.matrix(a);h <- nrow(a)
          f$forecast <- list(y=a,eta=as.numeric(state$exps[src,TT+seq_len(h)]),eta2=as.numeric(state$exps2[src,TT+seq_len(h)]),
            v=as.numeric(uf$E.uts[[src-1L]]),iv=as.numeric(uf$E.inv.uts[[src-1L]]),
            s=as.numeric(sf$E.sts[[src-1L]]),s2=as.numeric(sf$E.sts2[[src-1L]]))
        }
        q <- candidate(f,bounds,orders=c(16L,32L,64L,128L),tolerance=1e-8);xx <- legacy(q)
        rec <- captures[vapply(captures,function(z)identical(as.integer(z$source),as.integer(src)),FALSE)]
        if(!length(rec))stop("Captured attained Gaussian coordinate is missing")
        rec <- rec[[which.max(vapply(rec,function(z)as.numeric(z$iteration),0))]]
        gaussian_factor <- rec$factor;mu <- as.numeric(gaussian_factor$E.theta)
        V <- gaussian_factor$Sigma.LD;if(is.null(V))V <- gaussian_factor$Hess.LD
        if(length(mu)!=2L||!is.matrix(V))stop("Attained Gaussian parameters are unavailable")
        gauss1 <- qm3_gaussian_tilt(mu,V,p0,declared_bounds,rt,80L,11)
        gauss2 <- qm3_gaussian_tilt(mu,V,p0,declared_bounds,rt,120L,11)
        current <- c(sigma=gs$E.sigma[src],inv_sigma=gs$E.inv.sigma[src],gamma=gs$E.gam[src],
          a=gs$E.invb.inv.sigma[src],b=gs$E.a.invb.inv.sigma[src],c=gs$E.a2.invb.inv.sigma[src],
          d=gs$E.c.invb.absgam[src],e=gs$E.c.a.invb.absgam[src],f=gs$E.c2.invb.absgam2.sigma[src])
        structured <- c(sigma=xx$E.sigma,inv_sigma=xx$E.inv.sigma,gamma=xx$E.gam,coefs(xx))
        structured <- structured[names(gauss2)]
        gr <- eigen(qm3_gram(coefs(xx)),symmetric=TRUE,only.values=TRUE)$values
        saveRDS(list(fixture=f,candidate=q,legacy=xx,attained_gaussian=gaussian_factor,
          exact_Gaussian_moments=gauss2,current_Delta_moments=current,capture=rp),
          file.path(out,paste0("attained_",rt,"_source",src,".rds")))
        list(status=if(isTRUE(q$converged))"measured"else"inconclusive",
          metrics=list(capture=rp,capture_sha256=sha(rp),source_sha256=man$original_sha256,
            N=length(qm3_flatten_fixture(f)$y),integration_support=bounds,prior_support=support,
            declared_Gaussian_support=declared_bounds,precise_native_support=native_bounds,
            endpoint_adjustment=bounds-declared_bounds,
            structured=as.list(structured),attained_exact_Gaussian=as.list(gauss2),attained_Delta=as.list(current),
            Delta_minus_exact_Gaussian=as.list(current-gauss2),Gaussian_minus_structured=as.list(gauss2-structured),
            structured_Gram_eigenvalues=gr,diagnostics=q$diagnostics),
          reference_error=list(Gaussian_quadrature_refinement=max(abs(gauss1-gauss2))),
          detail="These compare two variational factor families and the attained Gaussian's Delta moments under frozen synthetic states/latents. They do not establish full posterior or predictive superiority, and do not prove that the captured Gaussian is the optimizer for this exact simultaneous frozen tuple.")
      })
    })
  }
}
tryCatch(switch(cfg$suite,basic=basic_suite(),quadrature=quadrature_suite(),attained=attained_suite(),stress=stress_suite()),
  error=function(e)record("structured.suite_execution","inconclusive","Candidate suite could not complete",detail=conditionMessage(e)))
counts <- as.list(table(vapply(rows,`[[`,"","status")))
jsonlite::write_json(list(configuration=cfg,rows=rows,warnings=warnings_seen,status_counts=counts,
  interpretation="Isolated candidate mathematics/consumption diagnostics only. No production selector, fitter, saved-result authority or manuscript was changed."),
  summary_path,auto_unbox=TRUE,pretty=TRUE,digits=16,null="null",na="null")
cat(jsonlite::toJSON(counts,auto_unbox=TRUE),"\n")
if(any(vapply(rows,function(r)r$status%in%c("fail","inconclusive","error"),FALSE)))quit(status=1L)
