#!/usr/bin/env Rscript
# Independent returned-factor diagnostics and selected actual-caller witnesses.
# Loading production scripts or fitting a model is never part of this checker.
av <- commandArgs(TRUE)
cfg <- list(repo_root=getwd(),suite="fit",route="all",family="exal",p0="",tolerance="1e-6",state_replay="TRUE")
i <- 1L
while(i<=length(av)) {
  if(!startsWith(av[i],"--")||i==length(av))stop("Expected --key value arguments")
  cfg[[gsub("-","_",substring(av[i],3L),fixed=TRUE)]]<-av[i+1L];i<-i+2L
}
stopifnot(requireNamespace("jsonlite",quietly=TRUE),requireNamespace("digest",quietly=TRUE))
repo<-normalizePath(cfg$repo_root,mustWork=TRUE)
if(is.null(cfg$output_dir))stop("--output-dir is required")
out<-normalizePath(cfg$output_dir,mustWork=FALSE)
if(dir.exists(out)||file.exists(out))stop("Output directory must be new")
if(startsWith(out,paste0(repo,"/")))stop("Numerical evidence must be outside the worktree")
dir.create(out,recursive=TRUE);out<-normalizePath(out)
rows<-list();active_case_id<-NULL;sha<-function(p)digest::digest(file=p,algo="sha256")
record<-function(id,status,scope,metric=NULL,detail=NULL,reference_error=0) {
  r<-list(id=id,case_id=active_case_id,status=status,scope=scope,metric=metric,reference_error=reference_error,detail=detail)
  rows[[length(rows)+1L]]<<-r
  cat(jsonlite::toJSON(r,auto_unbox=TRUE,digits=16,null="null",na="null"),"\n",file=file.path(out,"fit_checks_evidence.jsonl"),append=TRUE)
}
source(file.path(repo,"R","model_audit","quantile_math_v3.R"))
assignment_lhs<-function(x)if(is.call(x)&&is.symbol(x[[1]])&&as.character(x[[1]])%in%c("<-","="))paste(deparse(x[[2]],width.cutoff=500),collapse="")else""
collect_assignments<-function(x,lhs,descend_functions=FALSE) {
  ans<-list()
  walk<-function(z) {
    if(!is.call(z)&&!is.expression(z))return()
    if(is.call(z)&&identical(z[[1]],as.name("function"))&&!descend_functions)return()
    if(assignment_lhs(z)%in%lhs)ans[[length(ans)+1L]]<<-z
    for(k in seq_along(z))if(k>1L||is.expression(z))walk(z[[k]])
  };walk(x);ans
}
caller_assignments<-function(route,branch) {
  src<-file.path(repo,qm3_routes[[route]]);env<-new.env(parent=baseenv())
  owner<-qm3_top_function(src,"objective_deltas",env)
  if(branch=="main") {
    parts<-as.list(body(owner))[-1L]
    ii<-which(vapply(parts,function(x)is.call(x)&&identical(x[[1]],as.name("while"))&&grepl("FLAG",paste(deparse(x[[2]]),collapse=""),fixed=TRUE),FALSE))
    if(length(ii)!=1L)stop("Ambiguous main while-loop owner")
    a<-collect_assignments(parts[[ii]],c("FFF_j","QQQ_j"))
  } else {
    defs<-as.list(body(owner))[-1L]
    ii<-which(vapply(defs,function(x)qm3_assignment(x,"disc_w_materialize_theta_payload")&&is.call(x[[3]])&&identical(x[[3]][[1]],as.name("function")),FALSE))
    if(length(ii)!=1L)stop("Ambiguous initial-state-freeze seed owner")
    a<-collect_assignments(body(eval(defs[[ii]][[3]],env)),c("FFF_list_seed[[j]]","QQQ_list_seed[[j]]"))
  }
  if(length(a)!=2L)stop("Expected exactly two selected pseudodata assignments")
  list(expressions=a,source=src,source_sha256=sha(src),branch=branch)
}
pseudo_suite<-function() {
  routes<-if(cfg$route=="all")c("drop","keep")else cfg$route
  stopifnot(all(routes%in%c("drop","keep")))
  for(rt in routes)for(branch in c("main","seed")) {
    a<-caller_assignments(rt,branch)
    jsonlite::write_json(list(source=a$source,source_sha256=a$source_sha256,lexical_owner=if(branch=="main")
      "objective_deltas / main while(FLAG)"else"objective_deltas / disc_w_materialize_theta_payload",
      assignments=vapply(a$expressions,function(x)paste(deparse(x,width.cutoff=500),collapse="\n"),"")),
      file.path(out,paste0("actual_caller_",rt,"_",branch,".json")),auto_unbox=TRUE,pretty=TRUE)
    for(fam in c("al","exal"))for(pp in qm3_probabilities) {
      sig<-c(.2,.5,.9);gam<-if(fam=="al")c(0,0,0)else c(.005,.01,.015)
      point<-lapply(seq_len(3),function(j)qm3_coefficient_point(sig[j],gam[j],pp))
      g<-list(E.invb.inv.sigma=matrix(vapply(point,`[[`,0,"a")),
        E.a.invb.inv.sigma=matrix(vapply(point,`[[`,0,"b")),E.c.invb.absgam=matrix(vapply(point,`[[`,0,"d")))
      ss<-list(matrix(seq(.25,.95,length.out=36),12,3),matrix(seq(.4,1.1,length.out=16),8,2))
      iv<-list(matrix(seq(2,6,length.out=36),12,3),matrix(seq(3,8,length.out=16),8,2))
      e<-new.env(parent=baseenv());e$new.gamsig.out<-g;e$new.sts.out_f<-list(E.sts=ss);e$new.uts.out_f<-list(E.inv.uts=iv)
      e$FFF_list_seed<-e$QQQ_list_seed<-vector("list",2)
      errs<-list()
      for(jj in 1:2) {
        e$j<-jj;for(x in a$expressions)eval(x,e)
        actual_f<-if(branch=="main")e$FFF_j else e$FFF_list_seed[[jj]]
        actual_q<-if(branch=="main")e$QQQ_j else e$QQQ_list_seed[[jj]]
        # Source zero is the gauge; forecast-list source j belongs to factor row j+1.
        src<-jj+1L;z<-point[[src]]
        expected_f<-(z[["d"]]*ss[[jj]]*iv[[jj]]+z[["b"]])/(z[["a"]]*iv[[jj]])
        expected_q<-1/(z[["a"]]*iv[[jj]])
        errs[[jj]]<-list(forecast_source=jj,expected_factor_row=src,
          offset_max_abs_error=max(abs(actual_f-expected_f)),variance_max_abs_error=max(abs(actual_q-expected_q)),
          expected_precision_range=range(1/expected_q),actual_variance_range=range(actual_q))
      }
      maxerr<-max(unlist(lapply(errs,function(x)c(x$offset_max_abs_error,x$variance_max_abs_error))))
      record(paste("caller_index",rt,branch,fam,sprintf("p%02d",round(100*pp)),sep="_"),if(maxerr<1e-12)"pass"else"fail",
        "Actual selected main/seed forecast pseudodata expressions with asymmetric gauge/GloFAS/NWS factors",
        list(max_absolute_error=maxerr,by_source=errs),list(source_sha256=a$source_sha256,
          independent_reference="Expected precision and expected information use each member's source factor row j+1; no optimizer/native-state execution"),1e-14)
    }
  }
}
fit_suite<-function() {
  if(is.null(cfg$fit_dir))stop("--fit-dir containing loop_exit.rds and adapter_manifest.json is required")
  fitdir<-normalizePath(cfg$fit_dir,mustWork=TRUE)
  cap_path<-file.path(fitdir,"loop_exit.rds");manifest_path<-file.path(fitdir,"adapter_manifest.json")
  stopifnot(file.exists(cap_path),file.exists(manifest_path))
  cap<-readRDS(cap_path);man<-jsonlite::read_json(manifest_path,simplifyVector=TRUE)
  local<-cap$local_scope
  if(is.null(local))local<-list()
  val<-function(n,default=NULL) {
    if(!is.null(cap[[n]]))cap[[n]] else if(!is.null(local[[n]]))local[[n]] else default
  }
  route<-cfg$route
  if(route=="all") {
    route<-names(qm3_routes)[match(basename(man$original),unname(qm3_routes))]
    if(length(route)!=1L||is.na(route))stop("Cannot infer structural route")
  }
  stopifnot(route%in%names(qm3_routes))
  p0<-as.numeric(val("p0",cfg$p0));family<-cfg$family
  if(length(p0)!=1L||!is.finite(p0)||p0<=0||p0>=1)stop("Supply the actual target probability with --p0; approximate support roots are not used to infer it")
  policy<-cap$effective_policy;if(is.null(policy))policy<-list()
  if(isTRUE(policy$UNIV_AL_MODE)||isTRUE(policy$DISC_W_AL_MODE))family<-"al"
  if(!family%in%c("al","exal"))stop("Bad family")
  active_case_id<<-paste(route,family,sprintf("q%02d",round(100*p0)),basename(fitdir),sep="/")
  tol<-as.numeric(cfg$tolerance);stopifnot(is.finite(tol),tol>0)
  expected_src<-file.path(repo,qm3_routes[[route]])
  identity<-identical(sha(expected_src),man$original_sha256)
  source_tree<-parse(expected_src,keep.source=FALSE)
  policy_names<-unique(vapply(Filter(function(x)qm3_assignment(x)&&
    grepl("^(DISC_GAMSIG_|DISC_W_|UNIV_)|likelihood|strict",as.character(x[[2]]),ignore.case=TRUE)&&
    !(is.call(x[[3]])&&identical(x[[3]][[1]],as.name("function"))),as.list(source_tree)),
    function(x)as.character(x[[2]]),""))
  required_local_policy<-c("iter","max_iter","FLAG","crit_ELBO","conv.check","tol1")
  required_local_policy<-c(required_local_policy,if(route=="U")c("tol2","min_total_iters")else
    c("state_freeze_now","state_hold_now","latent_hold_now","gamsig_frozen_now","state_blend_alpha","cov_blend_alpha"))
  missing_policy<-setdiff(policy_names,names(policy))
  missing_local_policy<-required_local_policy[vapply(required_local_policy,function(n)is.null(val(n)),FALSE)]
  complete_policy<-length(policy_names)>0L&&!length(missing_policy)&&!length(missing_local_policy)&&is.list(cap$effective_environment)&&length(cap$effective_environment)>0L
  record("fit.capture_identity",if(identity)"pass"else"inconclusive","Recorded actual route/capture identity",
    list(route=route,family=family,p0=p0,capture=cap_path,capture_sha256=sha(cap_path),source_sha256=sha(expected_src),
      recorded_source_sha256=man$original_sha256,has_complete_scope=length(local)>0L,has_resolved_policy=length(policy)>0L,
      complete_policy=complete_policy,missing_resolved_policy=missing_policy,missing_local_policy=missing_local_policy),
    "Current-source replays are skipped when the saved source fingerprint differs")
  jsonlite::write_json(list(resolved_policy=policy,effective_environment=cap$effective_environment),
    file.path(out,"captured_effective_policy.json"),auto_unbox=TRUE,pretty=TRUE,null="null",na="null")
  scaled<-function(a,b) {
    a<-as.numeric(a);b<-as.numeric(b)
    if(length(a)!=length(b)||!length(a)||any(!is.finite(c(a,b))))return(Inf)
    max(abs(a-b)/(1+abs(b)))
  }
  relative_cov<-function(a,b) {
    a<-as.numeric(a);b<-as.numeric(b)
    if(length(a)!=length(b)||!length(a)||any(!is.finite(c(a,b))))return(Inf)
    max(abs(a-b))/max(1e-12,max(abs(b)))
  }
  covariance_info<-function(x,label) {
    d<-dim(x)
    if(is.null(d)||length(d)<2L||d[1]!=d[2])return(list(label=label,valid=FALSE,reason="not square"))
    x<-array(x,c(d[1],d[2],prod(d[-c(1,2)])))
    ans<-lapply(seq_len(dim(x)[3]),function(k) {
      z<-x[,,k];if(any(!is.finite(z)))return(c(symmetry=Inf,min_scaled_eigen=-Inf))
      ss<-max(1e-12,max(abs(z)));c(symmetry=max(abs(z-t(z)))/ss,min_scaled_eigen=min(eigen((z+t(z))/2,symmetric=TRUE,only.values=TRUE)$values)/ss)
    })
    a<-do.call(rbind,ans);list(label=label,valid=all(is.finite(a)),slices=nrow(a),
      maximum_scaled_symmetry_error=max(a[,1]),minimum_scaled_eigenvalue=min(a[,2]))
  }
  state<-val("new.theta.out");g<-val("new.gamsig.out");u<-val("new.uts.out");s<-val("new.sts.out")
  stopifnot(is.list(state),is.list(g),is.list(u),is.list(s))
  covs<-list(covariance_info(state$sC,"historical state"))
  if(is.list(state$sC_ens))for(j in seq_along(state$sC_ens))covs[[length(covs)+1L]]<-covariance_info(state$sC_ens[[j]],paste0("forecast state segment ",j))
  if(is.list(val("new.covs_list")))for(j in seq_along(val("new.covs_list")))covs[[length(covs)+1L]]<-covariance_info(val("new.covs_list")[[j]],paste0("forecast evolution covariance ",j))
  psd_ok<-all(vapply(covs,function(x)isTRUE(x$valid)&&x$maximum_scaled_symmetry_error<1e-8&&x$minimum_scaled_eigenvalue>=-1e-8,FALSE))
  record("fit.returned_state_covariances",if(psd_ok)"pass"else"fail","Finite symmetric positive-semidefinite returned state/evolution covariances",covs,
    "This is a covariance validity check, not a posterior-accuracy or convergence assertion")
  gs_names<-c("E.sigma","E.inv.sigma","E.gam","E.invb.inv.sigma","E.a.invb.inv.sigma","E.a2.invb.inv.sigma",
    "E.c.invb.absgam","E.c.a.invb.absgam","E.c2.invb.absgam2.sigma")
  finite<-all(vapply(gs_names,function(n)!is.null(g[[n]])&&all(is.finite(g[[n]])),FALSE))&&
    all(is.finite(state$sm))&&all(is.finite(u$E.uts))&&all(is.finite(u$E.inv.uts))&&
    all(is.finite(s$E.sts))&&all(is.finite(s$E.sts2))&&all(g$E.sigma>0)&&all(g$E.inv.sigma>0)&&all(g$E.invb.inv.sigma>0)
  record("fit.finite_returned_factors",if(finite)"pass"else"fail","Finite positive factors required for subsequent reference calculations",
    list(iterations=val("iter"),iteration_cap=val("max_iter"),FLAG=val("FLAG")),"A finite four-iteration smoke is not a fixed point")
  stopifnot(finite)
  gram_info<-lapply(seq_len(length(g$E.sigma)),function(j) {
    v<-c(a=g$E.invb.inv.sigma[j],b=g$E.a.invb.inv.sigma[j],c=g$E.a2.invb.inv.sigma[j],
         d=g$E.c.invb.absgam[j],e=g$E.c.a.invb.absgam[j],f=g$E.c2.invb.absgam2.sigma[j])
    mat<-qm3_gram(v)
    list(source=j,min_eigen=min(eigen((mat+t(mat))/2,symmetric=TRUE,only.values=TRUE)$values),
      scale_inverse_product=g$E.sigma[j]*g$E.inv.sigma[j],GIG_rate=g$E.a2.invb.inv.sigma[j]+2*g$E.inv.sigma[j])
  })
  coherent<-all(vapply(gram_info,function(z)z$min_eigen>=-1e-8&&z$scale_inverse_product>=1-1e-8&&z$GIG_rate>0,FALSE))
  record("fit.returned_coefficient_coherence",if(coherent)"pass"else"measured","Necessary joint-moment coherence of attained coefficient summaries",gram_info,
    "A violation can be caused by Delta moment approximation; report its magnitude before attributing it to a formula defect")
  obj<-as.numeric(val("seq.elbo"));objective_ok<-length(obj)>0L&&all(is.finite(obj))&&is.finite(as.numeric(val("ELBO")))
  record("fit.objective_finiteness",if(objective_ok)"pass"else"fail","Recorded objective/proxy sequence",
    list(length=length(obj),last=tail(obj,1),last_absolute_change=if(length(obj)>1)abs(diff(tail(obj,2)))else NULL,
      largest_drop=if(length(obj)>1)min(diff(obj))else NULL,reported_crit=val("crit_ELBO")),
    "No complete-ELBO or monotonicity assertion; stopping and posterior accuracy remain separate")
  stopping_names<-c("iter","max_iter","FLAG","crit_ELBO","conv.check","tol1","tol2","min_total_iters",
    "gamsig_update_iters","state_freeze_now","state_hold_now","latent_hold_now","gamsig_frozen_now",
    "state_blend_alpha","cov_blend_alpha","state_guard_count","last_state_guard_iter")
  record("fit.actual_policy_and_stopping",if(complete_policy)"pass"else"inconclusive","Resolved policy identity and terminal stopping state",
    setNames(lapply(stopping_names,val),stopping_names),list(resolved_policy_artifact="captured_effective_policy.json",
      required_resolved_names=policy_names,missing_resolved_names=missing_policy,missing_local_names=missing_local_policy,
      scope="Pass means policy values were captured; actual convergence is assessed with coordinate residuals separately"))
  TT<-as.integer(val("TT_sub",val("TT")));J<-as.integer(val("J"));FF<-val("FF");GG<-val("GG")
  mu_check<-variance_check<-matrix(NA_real_,J+1L,TT)
  for(t in seq_len(TT)) {
    h<-matrix(FF[,,t],nrow=dim(FF)[1]);mu_check[,t]<-as.numeric(t(h)%*%state$sm[,t])
    variance_check[,t]<-diag(t(h)%*%state$sC[,,t]%*%h)
  }
  projerr<-max(scaled(state$exps[,seq_len(TT),drop=FALSE],mu_check),scaled(state$exps2[,seq_len(TT),drop=FALSE],mu_check^2+variance_check))
  record("fit.returned_projection_identity",if(projerr<1e-9)"pass"else"fail","Independent loading projection of returned Gaussian state moments",
    list(maximum_scaled_error=projerr),"Mean and second moment are checked from FF, sm, and sC independently")
  y<-val("y",val("Y"));ens<-val("ensembles")
  # The active ensemble contract deliberately retains numeric data.frames.
  # A reference can flatten them only after preserving the declared matrix axes.
  numeric_matrix<-function(x,label) {
    if(is.data.frame(x)) {
      if(!all(vapply(x,is.numeric,FALSE)))stop(label," has a nonnumeric member column")
      x<-as.matrix(x)
    }
    if(!is.matrix(x)&&!(is.array(x)&&length(dim(x))==2L))stop(label," is not a two-dimensional numeric matrix-like object")
    if(!is.numeric(x)||any(!is.finite(x)))stop(label," is not finite numeric data")
    x
  }
  if(!is.null(y))y<-numeric_matrix(y,"captured historical y")
  if(is.list(ens))ens<-lapply(seq_along(ens),function(j)numeric_matrix(ens[[j]],paste0("captured ensemble ",j)))
  if(is.null(y)&&!is.null(cfg$fixture_dir)) {
    z<-read.csv(file.path(cfg$fixture_dir,"retros.csv"),check.names=FALSE)
    y<-t(as.matrix(z[,c("USGS","GloFAS","NWS3.0")[seq_len(J+1L)],drop=FALSE]))
  }
  if(is.null(y))stop("Historical observations not captured; --fixture-dir can supply declared synthetic retros.csv")
  y<-matrix(y,nrow=J+1L)[,seq_len(TT),drop=FALSE]
  u_f<-val("new.uts.out_f");s_f<-val("new.sts.out_f")
  blocks<-lapply(seq_len(J+1L),function(j)list(label=paste0("history/source",j),source=j,y=as.numeric(y[j,]),
    eta=as.numeric(state$exps[j,seq_len(TT)]),eta2=as.numeric(state$exps2[j,seq_len(TT)]),
    s=as.numeric(s$E.sts[j,]),s2=as.numeric(s$E.sts2[j,]),v=as.numeric(u$E.uts[j,]),iv=as.numeric(u$E.inv.uts[j,])))
  if(route!="U"&&is.list(ens))for(j in seq_along(ens)) {
    hz<-nrow(ens[[j]]);nmem<-ncol(ens[[j]]);src<-j+1L
    blocks[[length(blocks)+1L]]<-list(label=paste0("members/source",src),source=src,y=as.numeric(ens[[j]]),
      eta=rep(as.numeric(state$exps[src,TT+seq_len(hz)]),nmem),eta2=rep(as.numeric(state$exps2[src,TT+seq_len(hz)]),nmem),
      s=as.numeric(s_f$E.sts[[j]]),s2=as.numeric(s_f$E.sts2[[j]]),v=as.numeric(u_f$E.uts[[j]]),iv=as.numeric(u_f$E.inv.uts[[j]]))
  }
  latent_results<-list()
  for(b in blocks) {
    j<-b$source;a<-g$E.invb.inv.sigma[j];d<-g$E.c.invb.absgam[j];f<-g$E.c2.invb.absgam2.sigma[j]
    chi<-a*(b$y^2-2*b$y*b$eta+b$eta2)-2*d*(b$y-b$eta)*b$s+f*b$s2
    psi<-g$E.a2.invb.inv.sigma[j]+2*g$E.inv.sigma[j]
    valid<-all(is.finite(chi))&&all(chi>0)&&is.finite(psi)&&psi>0
    if(!valid) {
      latent_results[[b$label]]<-list(valid=FALSE,min_chi=min(chi),psi=psi);next
    }
    vstar<-sqrt(chi/psi)+1/psi;ivstar<-sqrt(psi/chi)
    if(family=="al") {sstar<-s2star<-rep(0,length(chi))} else {
      vv<-1/(1+f*b$iv);mm<-vv*(d*(b$y-b$eta)*b$iv-g$E.c.a.invb.absgam[j]);zz<-mm/sqrt(vv)
      mills<-exp(dnorm(zz,log=TRUE)-pnorm(zz,log.p=TRUE))
      sstar<-mm+sqrt(vv)*mills;s2star<-mm^2+vv+mm*sqrt(vv)*mills
      extreme<-which(zz < -6)
      for(k in extreme) {
        rr<-qm3_tn_integrals(mm[k],vv[k]);sstar[k]<-rr$mean;s2star[k]<-rr$second
      }
    }
    latent_results[[b$label]]<-list(valid=TRUE,observations=length(chi),min_chi=min(chi),psi=psi,
      scale_mixture_mean_residual=scaled(b$v,vstar),scale_mixture_inverse_residual=scaled(b$iv,ivstar),
      halfnormal_mean_residual=scaled(b$s,sstar),halfnormal_second_residual=scaled(b$s2,s2star))
  }
  valid_latents<-all(vapply(latent_results,function(z)isTRUE(z$valid),FALSE))
  latent_residual<-if(valid_latents)max(unlist(lapply(latent_results,function(z)unlist(z[grep("residual",names(z))]))))else Inf
  record("fit.exact_latent_coordinate_residual",if(!valid_latents)"fail"else if(latent_residual<tol)"pass"else"measured",
    "Independent simultaneous TN/GIG coordinate residuals holding all other returned factors fixed",
    list(maximum_scaled_residual=latent_residual,tolerance=tol,blocks=latent_results),
    "Residuals compare exact normalized coordinate moments, not old/new objective changes. Large residuals after four iterations indicate nonstationarity, not an algebra failure.")
  captures<-val("scale_factor_captures",list())
  captures<-captures[startsWith(names(captures),"loop/")]
  source_captures<-lapply(seq_len(J+1L),function(j) {
    a<-captures[vapply(captures,function(z)identical(as.integer(z$source),as.integer(j)),FALSE)]
    if(!length(a))return(NULL)
    a[[which.max(vapply(a,function(z)as.numeric(z$iteration),0))]]
  })
  updates_good<-all(vapply(source_captures,function(z)!is.null(z)&&is.finite(z$iteration),FALSE))
  record("fit.active_scale_updates",if(updates_good)"pass"else"inconclusive","Actual scale/skewness updates captured within the main loop",
    list(gamsig_update_iters=val("gamsig_update_iters"),sources=lapply(source_captures,function(z)if(is.null(z))NULL else list(source=z$source,iteration=z$iteration))),
    "An executed update is distinguished from an unfrozen update count and from attained convergence")
  precision_rows<-list();local_gradients<-numeric();precision_errors<-numeric();scale_targets_evaluated<-rep(FALSE,J+1L)
  for(j in seq_len(J+1L)) {
    zz<-source_captures[[j]];if(is.null(zz))next
    fact<-zz$factor;V<-fact$Sigma.LD;if(is.null(V))V<-fact$Hess.LD
    info<-covariance_info(V,paste0("source ",j," local numerical covariance"))
    match_return<-max(scaled(fact$E.sigma,g$E.sigma[j]),scaled(fact$E.gam,g$E.gam[j]))
    meta<-fact[grepl("^(laplace|guard|near_zero|split|coherence)",names(fact))]
    precision_rows[[j]]<-list(source=j,captured_iteration=zz$iteration,covariance=info,metadata=meta,
      captured_vs_returned_summary_residual=match_return)
    pri_g<-val("PriorGamma");pri_s<-val("PriorSigma")
    if(!identity||is.null(pri_g)||is.null(pri_s)||match_return>1e-8)next
    sup<-c(as.numeric(val("L",qm3_support(p0)[1])),as.numeric(val("U",qm3_support(p0)[2])))
    tsup<-if(route=="U")c(as.numeric(val("LL",min(sup[1]+.01,0))),as.numeric(val("UU",max(sup[2]-.01,0))))else sup
    b<-blocks[[j]]
    fz<-list(y=b$y,eta=b$eta,eta2=b$eta2,s=b$s,s2=b$s2,v=b$v,iv=b$iv,p0=p0,
      g=g$E.gam[j],sigma=g$E.sigma[j],prior_g=as.numeric(pri_g[j,]),prior_s=as.numeric(pri_s[j,]),support=sup)
    if(j>1L&&route!="U") {
      h<-nrow(ens[[j-1L]]);fz$forecast<-list(y=ens[[j-1L]],eta=as.numeric(state$exps[j,TT+seq_len(h)]),
        eta2=as.numeric(state$exps2[j,TT+seq_len(h)]),s=as.numeric(s_f$E.sts[[j-1L]]),s2=as.numeric(s_f$E.sts2[[j-1L]]),
        v=as.numeric(u_f$E.uts[[j-1L]]),iv=as.numeric(u_f$E.inv.uts[[j-1L]]))
    }
    if(family=="al") {
      st<-qm3_frozen_stats(fz,0);exactpoint<-st$beta/st$alpha
      rr<-scaled(fact$E.sigma,exactpoint);local_gradients<-c(local_gradients,rr)
      scale_targets_evaluated[j]<-is.finite(rr)
      precision_rows[[j]]$AL_transformed_mode_residual<-rr
      precision_rows[[j]]$AL_exact_IG_mean<-st$beta/(st$alpha-1)
      precision_rows[[j]]$AL_exact_IG_inverse_mean<-st$alpha/st$beta
      precision_rows[[j]]$AL_seed_log_scale_variance<-if(is.matrix(V))V[1,1]else NULL
      next
    }
    mu<-as.numeric(fact$E.theta);if(length(mu)!=2L||any(!is.finite(mu)))next
    target<-function(z)qm3_frozen_target(z[1],z[2],fz,tsup,route)
    hh<-1e-4
    grad<-vapply(1:2,function(k){dz<-c(0,0);dz[k]<-hh;(target(mu+dz)-target(mu-dz))/(2*hh)},0)
    knot<-qm3_gamma_inverse(0,tsup,route)
    precision_rows[[j]]$independent_log_target_gradient<-grad
    precision_rows[[j]]$distance_to_gamma_zero_knot<-abs(mu[2]-knot)
    local_gradients<-c(local_gradients,max(abs(grad)))
    scale_targets_evaluated[j]<-all(is.finite(grad))
    if(abs(mu[2]-knot)<=10*hh) {
      precision_rows[[j]]$curvature_scope<-"Too close to gamma=0 knot for a two-sided smooth-Hessian claim";next
    }
    H1<-qm3_fd_hessian(target,mu,hh);H2<-qm3_fd_hessian(target,mu,hh/2)
    ev<-eigen(-(H1+t(H1))/2,symmetric=TRUE,only.values=TRUE)$values
    precision_rows[[j]]$independent_precision_eigenvalues<-ev
    precision_rows[[j]]$Hessian_step_refinement<-max(abs(H1-H2))
    if(all(ev>0)&&is.matrix(V)) {
      ce<-relative_cov(V,solve(-H1));precision_errors<-c(precision_errors,ce)
      precision_rows[[j]]$covariance_vs_raw_precision_inverse<-ce
    }
    precision_rows[[j]]$curvature_scope<-"Independent frozen target; Gaussian factor restriction, damping, ridge, or fallback must be interpreted using the captured metadata"
  }
  local_cov_good<-length(precision_rows)==J+1L&&all(vapply(precision_rows,function(z)isTRUE(z$covariance$valid)&&z$covariance$minimum_scaled_eigenvalue>0,FALSE))
  record("fit.gamsig_local_precision_controls",if(local_cov_good)"measured"else"inconclusive",
    "Captured local covariance, guard/fallback metadata, independent frozen-target gradient and curvature",
    precision_rows,"Positive chosen covariance alone does not prove positive raw curvature or an unrestricted optimum; AL seed covariance is not an inverse-gamma posterior variance.")
  missing_variance<-is.null(g$V.sigma)&&!is.null(g$V.sig)
  record("fit.variance_argument_law","inconclusive","Scale point/factor variance versus driver argument and seed draw law",
    list(V_sigma_present=!is.null(g$V.sigma),V_sig_present=!is.null(g$V.sig),historical_name_mismatch=missing_variance,
      captured_seed_variances=lapply(precision_rows,function(z)z$AL_seed_log_scale_variance)),
    "The actual call reads V.sigma whereas initialization names V.sig. Renaming can replace a fallback log-scale variance with a unit-scale value; no rename or distributional-equivalence assumption is made here.")
  replay_residual<-Inf;compiler_qualified<-FALSE
  if(isTRUE(as.logical(cfg$state_replay))&&identity) {
    needed<-c("m0","C0","ex.df.mat","ex.df.mat.k","Ones","k","dM")
    if(route!="U")needed<-c(needed,"GG_list","FF_list","DF.MAT","DF.MAT_k","ensembles_forecast","Ones_ens","new.covs_list","epsilon","num_mem","ranges")
    missing<-needed[vapply(needed,function(n)is.null(val(n)),FALSE)]
    if(length(missing))record("fit.returned_factor_state_refresh","inconclusive","One actual state update using returned factors",detail=list(missing_capture=missing))else {
      native_src<-file.path(repo,switch(route,U="kalman.cpp",drop="DISC_kalman_synth.cpp",keep="DISC_kalman_synth_transfer_forecast.cpp"))
      cache_root<-cfg$native_cache;if(is.null(cache_root))cache_root<-file.path(dirname(fitdir),"native_cache")
      native_cache<-file.path(cache_root,paste0(basename(native_src),"_",sha(native_src)));dir.create(native_cache,recursive=TRUE,showWarnings=FALSE)
      build_keys<-c("PKG_CXXFLAGS","PKG_LIBS","LD_LIBRARY_PATH")
      build_statements<-setNames(vector("list",length(build_keys)),build_keys)
      for(x in as.list(source_tree))if(is.call(x)&&identical(x[[1]],as.name("Sys.setenv"))&&length(x)==2L) {
        aa<-as.list(x)[-1L];key<-names(aa)
        if(length(key)==1L&&key%in%build_keys) {
          if(!is.null(build_statements[[key]]))stop("Ambiguous top-level legacy compiler assignment: ",key)
          if(!is.character(aa[[1]])||length(aa[[1]])!=1L)stop("Compiler environment must be an exact literal legacy declaration")
          build_statements[[key]]<-x
        }
      }
      if(any(vapply(build_statements,is.null,FALSE)))stop("Missing one of the three exact legacy native-build declarations")
      previous_build<-Sys.getenv(build_keys,unset=NA_character_)
      on.exit({
        Sys.unsetenv(names(previous_build)[is.na(previous_build)])
        previous_present<-previous_build[!is.na(previous_build)]
        if(length(previous_present))do.call(Sys.setenv,as.list(previous_present))
      },add=TRUE)
      for(x in build_statements)eval(x,baseenv())
      expected_build<-vapply(build_statements,function(x)as.list(x)[[2L]],"")
      actual_build<-Sys.getenv(build_keys)
      compiler_qualified<-identical(unname(actual_build),unname(expected_build))
      jsonlite::write_json(list(legacy_source=expected_src,legacy_source_sha256=sha(expected_src),
        native_source=native_src,native_source_sha256=sha(native_src),cache=native_cache,
        exact_legacy_declarations=vapply(build_statements,function(x)paste(deparse(x,width.cutoff=500),collapse="\n"),""),
        expected_environment=as.list(expected_build),actual_environment=as.list(actual_build),qualified=compiler_qualified,
        R=R.version.string,library_paths=.libPaths()),file.path(out,"native_build_environment.json"),
        auto_unbox=TRUE,pretty=TRUE,null="null",na="null")
      record("fit.native_build_qualification",if(compiler_qualified)"pass"else"inconclusive",
        "Only the three exact top-level literal legacy native-build environment declarations are evaluated",
        list(environment=as.list(actual_build),manifest="native_build_environment.json",native_source_sha256=sha(native_src)),
        "No statistical source expression is changed; native binding is compiled/loaded only after qualification")
      stopifnot(compiler_qualified)
      ne<-new.env(parent=baseenv());Rcpp::sourceCpp(native_src,env=ne,cacheDir=native_cache,rebuild=FALSE)
      F<-matrix(NA_real_,J+1L,TT);Q<-array(0,c(J+1L,J+1L,TT))
      for(j in seq_len(J+1L)) {
        w<-g$E.invb.inv.sigma[j]*u$E.inv.uts[j,]
        F[j,]<-(g$E.c.invb.absgam[j]*s$E.sts[j,]*u$E.inv.uts[j,]+g$E.a.invb.inv.sigma[j])/w
        for(t in seq_len(TT))Q[j,j,t]<-1/w[t]
      }
      args<-list(GG,val("m0"),val("C0"),F,Q,FF,y,val("ex.df.mat"),val("ex.df.mat.k"),val("Ones"),
        val("p"),J,val("ppx"),val("TT"),val("k"),val("dM"))
      if(route!="U") {
        rg<-as.integer(val("ranges"));nm<-as.integer(val("num_mem"));cuts<-sort(unique(c(0L,rg)))
        Ff<-Qf<-vector("list",length(rg))
        for(seg in seq_along(rg)) {
          times<-seq.int(cuts[seg]+1L,cuts[seg+1L]);active<-which(rg>=max(times))
          offsets<-variances<-list()
          for(j in active) {
            src<-j+1L;iv<-u_f$E.inv.uts[[j]][times,,drop=FALSE];ss<-s_f$E.sts[[j]][times,,drop=FALSE]
            w<-g$E.invb.inv.sigma[src]*iv
            offsets[[length(offsets)+1L]]<-(g$E.c.invb.absgam[src]*ss*iv+g$E.a.invb.inv.sigma[src])/w
            variances[[length(variances)+1L]]<-1/w
          }
          Ff[[seg]]<-t(do.call(cbind,offsets));qv<-t(do.call(cbind,variances))
          Qf[[seg]]<-array(0,c(nrow(qv),nrow(qv),ncol(qv)))
          for(t in seq_len(ncol(qv)))Qf[[seg]][,,t]<-diag(qv[,t],nrow(qv))
        }
        args<-c(args,list(val("GG_list"),val("FF_list"),Ff,Qf,val("DF.MAT"),val("DF.MAT_k"),
          val("ensembles_forecast"),rg,val("Ones_ens"),sum(nm),nm,val("new.covs_list"),val("epsilon")))
      }
      fresh<-do.call(if(route=="U")ne$update_theta_cpp else ne$DISC_update_theta_synth_cpp_W,args)
      residuals<-list(history_mean=scaled(state$sm,fresh$sm),history_covariance=relative_cov(state$sC,fresh$sC))
      if(route!="U")for(j in seq_along(state$sm_ens)) {
        residuals[[paste0("forecast_mean_segment",j)]]<-scaled(state$sm_ens[[j]],fresh$sm_ens[[j]])
        residuals[[paste0("forecast_covariance_segment",j)]]<-relative_cov(state$sC_ens[[j]],fresh$sC_ens[[j]])
      }
      replay_residual<-max(unlist(residuals))
      saveRDS(list(state_refresh=fresh,residuals=residuals,source_sha256=sha(native_src)),file.path(out,"returned_factor_state_refresh.rds"))
      record("fit.returned_factor_state_refresh",if(replay_residual<tol)"pass"else"measured",
        "One actual native state-update map using returned scale, latent and evolution factors",
        list(maximum_scaled_residual=replay_residual,tolerance=tol,blocks=residuals,native_source_sha256=sha(native_src),cache=native_cache),
        "Means use max |a-b|/(1+|b|); covariance blocks use max |a-b|/max(1e-12,max|b|). This measures returned-factor consistency; independent fixed-W native correctness has separate evidence. Adaptive discount construction and numerical policy are not a full-joint posterior oracle.")
    }
  } else record("fit.returned_factor_state_refresh","inconclusive","One actual state update using returned factors",
    detail="Replay disabled or source fingerprint changed")
  covariance_map_residual<-if(route=="U")0 else Inf
  if(route!="U") {
    W<-val("new.covs_list");GL<-val("GG_list");eps<-val("epsilon");cf<-val("c_factor")
    if(is.list(W)&&is.list(GL)&&!is.null(eps)&&!is.null(cf)&&!is.null(state$W_T)) {
      wrows<-list();pp<-as.integer(val("p"));taildim<-as.integer(val("ppx"));minimum_raw_eigen<-Inf
      for(seg in seq_along(W)) {
        dh<-dim(W[[seg]])[1];nt<-dim(W[[seg]])[3]
        select<-function(full_dim)if(route=="keep")c(seq_len(dh-taildim),seq.int(full_dim-taildim+1L,full_dim))else seq_len(dh)
        idxprior<-select(nrow(state$W_T));prior<-state$W_T[idxprior,idxprior,drop=FALSE]
        for(t in seq_len(nt)) {
          Ct<-state$sC_ens[[seg]][,,t];mt<-as.numeric(state$sm_ens[[seg]][,t])
          if(t>1L) {Cprev<-state$sC_ens[[seg]][,,t-1L];mprev<-as.numeric(state$sm_ens[[seg]][,t-1L])} else if(seg==1L) {
            idx<-select(nrow(state$sm));Cprev<-state$sC[idx,idx,TT,drop=FALSE];dim(Cprev)<-c(dh,dh);mprev<-state$sm[idx,TT]
          } else {
            pn<-ncol(state$sm_ens[[seg-1L]]);idx<-select(nrow(state$sm_ens[[seg-1L]]))
            Cprev<-state$sC_ens[[seg-1L]][idx,idx,pn,drop=FALSE];dim(Cprev)<-c(dh,dh);mprev<-state$sm_ens[[seg-1L]][idx,pn]
          }
          G<-if(length(dim(GL[[seg]]))==3L)GL[[seg]][,,t]else GL[[seg]]
          A<-G%*%Cprev%*%t(G);R<-A+W[[seg]][,,t];innovation<-mt-as.numeric(G%*%mprev)
          cross<-A%*%solve(R,Ct)
          quadratic<-A+Ct+tcrossprod(innovation)-cross-t(cross)
          raw<-eps/(eps+1)*cf*prior+quadratic/(eps+1);raw<-(raw+t(raw))/2
          mine<-min(eigen(raw,symmetric=TRUE,only.values=TRUE)$values);minimum_raw_eigen<-min(minimum_raw_eigen,mine)
          wrows[[length(wrows)+1L]]<-list(segment=seg,step=t,relative_residual=relative_cov(W[[seg]][,,t],raw),raw_minimum_eigenvalue=mine)
        }
      }
      covariance_map_residual<-max(vapply(wrows,`[[`,0,"relative_residual"))
      record("fit.plugin_evolution_covariance_residual",if(minimum_raw_eigen<0)"measured"else if(covariance_map_residual<tol)"pass"else"measured",
        "Unregularized plug-in forecast covariance update evaluated at returned state/covariance summaries",
        list(maximum_relative_residual=covariance_map_residual,minimum_raw_eigenvalue=minimum_raw_eigen,blocks=wrows),
        "Uses the algorithm's plug-in cross-covariance A(A+W)^-1 C and the required keep/drop boundary projection. This is not an exact inverse-Wishart variational coordinate. Floors, blending and guards can change the numerical map; negative raw eigenvalues require policy interpretation.")
    } else record("fit.plugin_evolution_covariance_residual","inconclusive","Plug-in forecast covariance map",
      detail="Required returned W, state W_T, transition or hyperparameters were not captured")
  }
  at_cap<-isTRUE(val("FLAG"))||(!is.null(val("iter"))&&!is.null(val("max_iter"))&&val("iter")>=val("max_iter"))
  modifiers<-lapply(c("state_freeze_now","state_hold_now","latent_hold_now","gamsig_frozen_now","state_blend_alpha","cov_blend_alpha"),val)
  names(modifiers)<-c("state_freeze_now","state_hold_now","latent_hold_now","gamsig_frozen_now","state_blend_alpha","cov_blend_alpha")
  gradmax<-if(length(local_gradients))max(local_gradients)else Inf
  frozen<-any(vapply(modifiers[1:4],isTRUE,FALSE))
  all_scale_targets<-length(scale_targets_evaluated)==J+1L&&all(scale_targets_evaluated)
  prerequisites<-c(source_identity=identity,active_updates=updates_good,state_covariances_valid=psd_ok,
    factors_finite=finite,objective_finite=objective_ok,all_source_scale_targets=all_scale_targets,
    complete_resolved_policy=complete_policy,local_scale_covariances_valid=local_cov_good,native_build_qualified=compiler_qualified)
  eligible<-all(prerequisites)&&!at_cap&&!frozen&&latent_residual<tol&&replay_residual<tol&&covariance_map_residual<tol&&gradmax<1e-3&&coherent
  record("fit.returned_factor_stationarity_gate",if(eligible)"pass"else"inconclusive",
    "Necessary exact-coordinate/state refresh diagnostics at returned factors",
    list(prerequisites=as.list(prerequisites),scale_target_evaluated_by_source=as.list(scale_targets_evaluated),
      iteration_cap_or_FLAG_active=at_cap,maximum_latent_residual=latent_residual,maximum_state_refresh_residual=replay_residual,
      maximum_plugin_covariance_map_residual=covariance_map_residual,
      maximum_frozen_scale_target_gradient_or_AL_mode_residual=gradmax,modifiers=modifiers,tolerance=tol),
    "A four-iteration cap is explicitly inconclusive. Passing establishes these necessary local diagnostics only: the plug-in forecast-W update, Laplace factor restriction, numerical policy and global variational/posterior accuracy require separate interpretation.")
}
tryCatch(if(cfg$suite=="pseudoindex")pseudo_suite()else if(cfg$suite=="fit")fit_suite()else stop("Unknown suite"),
  error=function(e)record("fit.checker_execution","inconclusive","Checker could not complete",detail=conditionMessage(e)))
jsonlite::write_json(list(configuration=cfg,rows=rows,status_counts=as.list(table(vapply(rows,`[[`,"","status")))),
  file.path(out,"fit_checks_summary.json"),auto_unbox=TRUE,pretty=TRUE,digits=16,null="null",na="null")
cat(jsonlite::toJSON(as.list(table(vapply(rows,`[[`,"","status"))),auto_unbox=TRUE),"\n")
if(any(vapply(rows,function(x)x$status=="fail",FALSE)))quit(status=1L)
