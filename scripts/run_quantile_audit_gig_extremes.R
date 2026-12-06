#!/usr/bin/env Rscript
# Isolated actual lexical GIG helpers versus independent concentrated references.
# This script does not initialize or fit a model, compile native code, or edit sources.
av<-commandArgs(TRUE);cfg<-list(repo_root=getwd())
i<-1L
while(i<=length(av)) {
  if(!startsWith(av[i],"--")||i==length(av))stop("Expected --key value arguments")
  cfg[[gsub("-","_",substring(av[i],3L),fixed=TRUE)]]<-av[i+1L];i<-i+2L
}
for(p in c("jsonlite","digest","expint"))if(!requireNamespace(p,quietly=TRUE))stop("Missing package ",p)
if(is.null(cfg$output_dir))stop("--output-dir is required")
repo<-normalizePath(cfg$repo_root,mustWork=TRUE);out<-normalizePath(cfg$output_dir,mustWork=FALSE)
if(dir.exists(out)||file.exists(out))stop("Output directory must be new")
if(startsWith(out,paste0(repo,"/")))stop("Numerical evidence belongs outside the worktree")
dir.create(out,recursive=TRUE);out<-normalizePath(out)
source(file.path(repo,"R","model_audit","quantile_math_v3.R"))
rows<-list();sha<-function(p)digest::digest(file=p,algo="sha256")
record<-function(id,status,scope,metric=NULL,reference_error=NULL,detail=NULL) {
  r<-list(id=id,status=status,scope=scope,metric=metric,reference_error=reference_error,detail=detail)
  rows[[length(rows)+1L]]<<-r
  cat(jsonlite::toJSON(r,auto_unbox=TRUE,digits=16,null="null",na="null"),"\n",
    file=file.path(out,"gig_extremes_evidence.jsonl"),append=TRUE)
}
paired_baseline_x_grid<-c(.01,1,20,50,51,350,750,1500)
x_grid<-sort(c(paired_baseline_x_grid,400,600))
eta_grid<-c(.02,1,35)
ratio_reference<-function(x,tol=1e-12)stats::integrate(function(t)exp(-t)/(2*x+t),
  0,Inf,rel.tol=tol,abs.tol=1e-15,subdivisions=1000L)
gig_reference<-function(chi,psi,width=12,tol=1e-12) {
  # W=sqrt(x)*(log V-log eta). The log kernel is centered and scaled before
  # integration, avoiding a peak whose width decreases as x grows.
  x<-sqrt(chi)*sqrt(psi);logeta<-(log(chi)-log(psi))/2;rootx<-sqrt(x)
  mode<-rootx*asinh(.5/x)
  lk<-function(w).5*w/rootx-2*x*sinh(w/(2*rootx))^2
  anchor<-lk(mode);lo<-mode-width;hi<-mode+width
  integral<-function(f)stats::integrate(function(w) {
    ll<-lk(w)-anchor;v<-f(w,ll)*exp(ll);v[!is.finite(v)&exp(ll)==0]<-0;v
  },lo,hi,rel.tol=tol,abs.tol=1e-15,subdivisions=1000L)
  den<-integral(function(w,ll)rep(1,length(w)))
  logZ<-log(den$value)
  mw<-integral(function(w,ll)w)
  hw<-integral(function(w,ll)-(ll-logZ))
  evlog<-logeta+mw$value/den$value/rootx
  entropy<-hw$value/den$value-.5*log(x)+evlog
  list(log=evlog,entropy=entropy,lower=lo,upper=hi,
    normalized_integration_error=max(den$abs.error,mw$abs.error,hw$abs.error)/den$value)
}
reference_cache<-list()
for(x in x_grid) {
  rr<-ratio_reference(x);rc<-ratio_reference(x,1e-10)
  api<-expint::expint_E1(2*x,scale=TRUE)
  er<-abs(api-rr$value)
  record(paste0("scaled_E1_api_x",format(x,scientific=FALSE,trim=TRUE)),if(is.finite(api)&&er<1e-10)"pass"else"fail",
    "Installed supported scaled E1 API versus independent positive integral",
    list(x=x,paired_baseline_x=x%in%paired_baseline_x_grid,API=api,integral=rr$value,absolute_error=er),
    list(integrator_estimate=rr$abs.error,tolerance_refinement=abs(rr$value-rc$value)),
    "Reference is integral_0^Inf exp(-t)/(2*x+t) dt, not the scaled E1 API")
  for(eta in eta_grid) {
    chi<-x*eta;psi<-x/eta
    fine<-gig_reference(chi,psi,14,1e-12);coarse<-gig_reference(chi,psi,12,1e-10)
    logref<-log(eta)+rr$value
    href<-.5*(1+log(2*pi)+log(chi)-log(psi)-log(x)+rr$value)
    agreement<-max(abs(fine$log-logref),abs(fine$entropy-href))
    refinement<-max(abs(fine$log-coarse$log),abs(fine$entropy-coarse$entropy))
    key<-paste(x,eta,sep="/")
    reference_cache[[key]]<-list(x=x,eta=eta,chi=chi,psi=psi,ratio=rr$value,log=logref,entropy=href,
      quadrature=fine,agreement=agreement,refinement=refinement,
      error=list(ratio_integrator_estimate=rr$abs.error,normalized_GIG_integrator_estimate=fine$normalized_integration_error,
        separate_integral_identity_agreement=agreement,concentration_scaled_domain_tolerance_refinement=refinement))
  }
}
for(route in names(qm3_routes)) {
  e<-qm3_route_environment(repo,route);e$p0<-.5
  src<-file.path(repo,qm3_routes[[route]])
  defs<-c("gig_entrop","update_uts",if(exists("Kprime_over_K_half",e,inherits=FALSE))"Kprime_over_K_half"else"Kprime")
  jsonlite::write_json(list(route=route,source=src,source_sha256=sha(src),lexical_owner=attr(e,"lexical_owner"),
    indices=attr(e,"lexical_indices"),definitions=setNames(lapply(defs,function(n)paste(deparse(get(n,e),width.cutoff=500),collapse="\n")),defs)),
    file.path(out,paste0("actual_lexical_helpers_",route,".json")),auto_unbox=TRUE,pretty=TRUE,null="null")
  for(x in x_grid)for(eta in eta_grid) {
    ref<-reference_cache[[paste(x,eta,sep="/")]];warn<-character()
    actual<-tryCatch(withCallingHandlers({
      ratio<-if(exists("Kprime_over_K_half",e,inherits=FALSE))e$Kprime_over_K_half(x) else
        e$Kprime(x)/exp(.5*(log(pi)-log(2*x))-x)
      raw_entropy<-e$gig_entrop(ref$psi,ref$chi)
      # A coherent p0=.5, gamma=0 point coefficient fixture: sigma=2/psi,
      # B=8, a=psi/16. Its positive state second moment sets chi exactly.
      a<-ref$psi/16
      u<-e$update_uts(y=0,exps=0,exps2=ref$chi/a,sts=0,sts2=0,
        inv.sigma=ref$psi/2,a2.invb.inv.sigma=0,invb.inv.sigma=a,
        c.invb.absgam=0,c2.invb.absgam2.sigma=0)
      list(ratio=ratio,raw_entropy=raw_entropy,log=u$E.log.uts,entropy=u$tot.entrop,
        mean=u$E.uts,inverse=u$E.inv.uts,chi=u$uts.chi,psi=u$uts.psi)
    },warning=function(w){warn<<-c(warn,conditionMessage(w));invokeRestart("muffleWarning")}),
      error=function(err)list(error=conditionMessage(err)))
    good_ref<-is.finite(ref$agreement)&&ref$agreement<2e-9&&ref$refinement<2e-9
    if(!is.null(actual$error)) {
      status<-"inconclusive";err<-NULL
    } else {
      err<-c(ratio=abs(actual$ratio-ref$ratio),Elog=abs(actual$log-ref$log),
        raw_entropy=abs(actual$raw_entropy-ref$entropy),active_entropy=abs(actual$entropy-ref$entropy),
        mean_scaled=abs(actual$mean-(eta+1/ref$psi))/(1+abs(eta+1/ref$psi)),
        inverse_scaled=abs(actual$inverse-1/eta)/(1+abs(1/eta)))
      status<-if(!good_ref)"inconclusive"else if(all(is.finite(err))&&max(err)<1e-8)"pass"else"fail"
    }
    record(paste("actual_GIG",route,paste0("x",format(x,scientific=FALSE,trim=TRUE)),paste0("eta",eta),sep="_"),status,
      "Actual isolated lexical GIG helpers and active Elog/entropy update",
      list(route=route,x=x,paired_baseline_x=x%in%paired_baseline_x_grid,chi=ref$chi,psi=ref$psi,chi_over_psi=eta^2,actual=actual,
        reference=list(ratio=ref$ratio,Elog=ref$log,entropy=ref$entropy),absolute_or_scaled_errors=as.list(err)),
      ref$error,list(warnings=warn,scope="One positive GIG coordinate; no native fit or complete CAVI iteration",
        zero_fallback="Finite zero substituted by an active helper is compared with the actual reference and does not count as success"))
  }
}
jsonlite::write_json(list(configuration=cfg,reference_grid=list(x=x_grid,eta=eta_grid,paired_baseline_x=paired_baseline_x_grid,additional_x=c(400,600)),source_hashes=as.list(setNames(vapply(file.path(repo,qm3_routes),sha,""),names(qm3_routes))),
  packages=list(expint_version=as.character(packageVersion("expint")),expint_path=find.package("expint")),
  rows=rows,status_counts=as.list(table(vapply(rows,`[[`,"","status")))),file.path(out,"gig_extremes_summary.json"),
  auto_unbox=TRUE,pretty=TRUE,digits=16,null="null",na="null")
cat(jsonlite::toJSON(as.list(table(vapply(rows,`[[`,"","status"))),auto_unbox=TRUE),"\n")
if(any(vapply(rows,function(x)x$status=="fail",FALSE)))quit(status=1L)
