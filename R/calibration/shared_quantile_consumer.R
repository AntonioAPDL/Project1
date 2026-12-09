# Bounded synthetic qualification of the existing AL/exAL fitting programs.
# The adapter changes data loading and retains the actual driver coordinates.
# It never grants permission for real-data fits or source adoption.

shared_quantile_require <- function(ok, text) if (!isTRUE(ok)) stop(text, call.=FALSE)
shared_quantile_hash <- function(path) digest::digest(file=path,algo="sha256")

# Missing channels are represented for the existing dense state kernel by
# independent N(0,1) auxiliaries with exactly zero loading. Their likelihood
# is constant in the state. They are omitted from every other coordinate and
# from the observed-data objective; this is exact row deletion, not imputation
# or an infinite-variance approximation.
shared_quantile_state_arguments <- function(args) {
  shared_quantile_require(!any(is.nan(args$y)|is.infinite(args$y)),"Only explicit NA values denote absent observations")
  mask<-is.finite(args$y)
  if(all(mask))return(args)
  shared_quantile_require(is.matrix(args$y)&&is.array(args$FF)&&is.array(args$ex_q),"Invalid native observation arrays")
  for(t in seq_len(ncol(args$y)))for(j in which(!mask[,t])) {
    args$y[j,t]<-0;args$ex_f[j,t]<-0;args$FF[,j,t]<-0
    args$ex_q[j,,t]<-0;args$ex_q[,j,t]<-0;args$ex_q[j,j,t]<-1
  }
  args
}

shared_quantile_wrap_native <- function(fn) {
  force(fn)
  function(...) {
    call<-match.call(fn,call=sys.call(),expand.dots=TRUE)
    args<-lapply(as.list(call)[-1L],eval,envir=parent.frame())
    shared_quantile_require(!any(is.nan(args$y)|is.infinite(args$y)),"Only explicit NA values denote absent observations")
    mask<-is.finite(args$y)
    if(all(mask))return(do.call(fn,args))
    out<-do.call(fn,shared_quantile_state_arguments(args))
    if(!is.null(out$standard_forecast_errors))out$standard_forecast_errors[!mask]<-NA_real_
    out$shared_observed_counts<-rowSums(mask)
    out$shared_missing_state_method<-"exact_zero_loading_independent_unit_auxiliary"
    out
  }
}

shared_quantile_wrap_latent <- function(fn,name) {
  force(fn);force(name)
  function(...) {
    call<-match.call(fn,call=sys.call(),expand.dots=TRUE)
    args<-lapply(as.list(call)[-1L],eval,envir=parent.frame())
    shared_quantile_require(!any(is.nan(args$y)|is.infinite(args$y)),"Only explicit NA values denote absent observations")
    observed<-is.finite(args$y);n<-length(observed)
    if(all(observed))return(do.call(fn,args))
    for(key in names(args))if(is.numeric(args[[key]])&&length(args[[key]])==n)args[[key]]<-args[[key]][observed]
    if("TTT"%in%names(args))args$TTT<-sum(observed)
    if(!any(observed))stop("An entire latent call has no observations; use a source with at least one observed history row",call.=FALSE)
    out<-do.call(fn,args)
    fields<-if(name=="update_sts")c("E.sts","E.sts2","sts.mu","sts.sig2")else c("E.uts","E.inv.uts","uts.chi")
    for(key in fields)if(!is.null(out[[key]])) {
      x<-rep(NA_real_,n);x[observed]<-rep(out[[key]],length.out=sum(observed));out[[key]]<-x
    }
    out$observed_count<-sum(observed);out$observed_mask<-observed
    out
  }
}

shared_quantile_observed_col_means <- function(y) {
  z<-colMeans(y,na.rm=TRUE);z[colSums(is.finite(y))==0L]<-NA_real_;z
}

shared_quantile_guard_values <- function(values,block,y_history) {
  if(!identical(block,"history")||is.null(y_history)||!anyNA(y_history))return(values)
  shared_quantile_require(!any(is.nan(y_history)|is.infinite(y_history)),"Only explicit NA values denote absent history")
  mask<-as.vector(!is.na(y_history))
  shared_quantile_require(length(values)==length(mask),"Historical diagnostic cells and explicit observation mask differ")
  values[mask]
}

# Adapt only the existing diagnostic's history-summary input. Its observed
# cells, forecast checks, thresholds and failure policy remain unchanged.
shared_quantile_wrap_pseudodata_guard <- function(fn) {
  count<-0L
  walk<-function(x) {
    if(!is.call(x)&&!is.expression(x))return(x)
    if(is.call(x)&&identical(x[[1L]],as.name("function"))) {x[[3L]]<-walk(x[[3L]]);return(x)}
    for(i in seq_along(x))if((i>1L||is.expression(x))&&(is.call(x[[i]])||is.expression(x[[i]])))x[[i]]<-walk(x[[i]])
    if(is.call(x)&&length(x)==3L&&is.symbol(x[[1L]])&&as.character(x[[1L]])%in%c("<-","=")&&identical(x[[2L]],as.name("vals"))) {
      count<<-count+1L
      return(as.call(list(as.name("{"),x,quote(vals<-shared_quantile_guard_values(vals,block,y_history)))))
    }
    x
  }
  body(fn)<-walk(body(fn));shared_quantile_require(count==1L,"Expected exactly one pseudodata diagnostic values anchor")
  fn
}

# Arbitrary observed-only filtered starting coordinates for masked histories.
# The complete-data branch calls the original filter/smoother unchanged.
shared_quantile_wrap_initial_filter <- function(fn) {
  force(fn)
  function(y,model,df,dim.df,s.priors=list(l0=1,S0=10),just.lik=FALSE) {
    if(all(is.finite(y)))return(fn(y,model,df,dim.df,s.priors,just.lik))
    shared_quantile_require(!just.lik,"Missing initialization is used only for starting coordinates")
    Tn<-length(y);d<-length(model$m0);m<-matrix(0,Tn,d);s<-numeric(Tn)
    C<-as.matrix(model$C0);mu<-as.numeric(model$m0);v<-s.priors$S0;nu<-s.priors$l0
    D<-get("make_df_mat",environment(fn),inherits=TRUE)(df,dim.df,d)
    for(t in seq_len(Tn)) {
      G<-model$GG[,,t];F<-model$FF[,1L,t];a<-drop(G%*%mu);P<-G%*%C%*%t(G);R<-P+D*P
      if(is.finite(y[t])) {
        Q<-drop(1+crossprod(F,R%*%F));e<-y[t]-sum(F*a);A<-drop(R%*%F)/Q
        mu<-a+A*e;C<-R-tcrossprod(A)*Q;v<-nu*v/(nu+1)+e^2/Q/(nu+1);nu<-nu+1
      } else {mu<-a;C<-R}
      C<-(C+t(C))/2;m[t,]<-mu;s[t]<-v
    }
    list(m=m,s=s,observed_count=sum(is.finite(y)),initialization_only=TRUE)
  }
}

shared_quantile_mask_factor_update <- function(frame,route,p0,bounds,prior_bounds=bounds) {
  keys<-c("y","nn","prior_g","prior_s","exps","exps2","sts","sts2","uts","inv.uts")
  args<-mget(keys,frame,inherits=FALSE)
  old_nn<-args$nn;old_exps<-args$exps;old_exps2<-args$exps2
  if(all(is.finite(args$y[seq_len(args$nn)])))return(.shared_original_qph_update(frame,route,p0,bounds,prior_bounds))
  take<-which(is.finite(args$y[seq_len(args$nn)]));shared_quantile_require(length(take)>0L,"A source requires at least one observed historical row")
  for(key in c("y","exps","exps2","sts","sts2","uts","inv.uts"))args[[key]]<-as.numeric(args[[key]])[take]
  args$nn<-length(take)
  for(key in c("Climate_Center","ensembles_j","num_mem_j","k_forecast","sts_f","sts2_f","uts_f","inv.uts_f"))
    if(exists(key,frame,inherits=FALSE))args[[key]]<-get(key,frame,inherits=FALSE)
  if(isTRUE(args$Climate_Center)) {
    future<-old_nn+seq_len(args$k_forecast)
    args$exps<-c(args$exps,as.numeric(old_exps)[future]);args$exps2<-c(args$exps2,as.numeric(old_exps2)[future])
  }
  al<-get0(if(route=="U")"UNIV_AL_MODE"else"DISC_W_AL_MODE",frame,inherits=TRUE,ifnotfound=FALSE)
  args$p0<-p0;native<-qsc_native_support(p0);args$bounds<-c(max(bounds[1],native[1]),min(bounds[2],native[2]))
  args$prior_bounds<-prior_bounds;args$family<-if(al)"al"else"exal"
  args$source_id<-paste0(route,"/",get0("j",frame,inherits=TRUE,ifnotfound=1L));args$iteration<-get0("iter",frame,inherits=TRUE,ifnotfound=0L)
  out<-do.call(qfe_update,args);out$requested_support<-bounds;out$support_adjustment<-args$bounds-bounds
  out
}

shared_quantile_mask_initialize <- function(bundle,frame,route) {
  y<-get("y",frame,inherits=TRUE)
  if(all(is.finite(y)))return(.shared_original_qph_initialize(bundle,frame,route))
  nn<-get(if(route=="U")"TT"else"TT_sub",frame,inherits=TRUE)
  support<-qph_factor_supports(frame,route);S<-nrow(bundle$E.sigma)
  getv<-function(key)get(key,frame,inherits=TRUE)
  theta<-getv("new.theta.out");s<-getv("new.sts.out");u<-getv("new.uts.out")
  arrays<-list(y=y,exps=theta$exps,exps2=theta$exps2,sts=s$E.sts,sts2=s$E.sts2,uts=u$E.uts,inv.uts=u$E.inv.uts)
  al<-isTRUE(getv(if(route=="U")"UNIV_AL_MODE"else"DISC_W_AL_MODE"));counts<-integer(S)
  for(j in seq_len(S)) {
    take<-which(is.finite(y[j,seq_len(nn)]));counts[j]<-length(take)
    shared_quantile_require(length(take)>0,"Every consumed source requires at least one observed historical value")
    args<-lapply(arrays,function(a)as.numeric(a[j,take]));args$nn<-length(take)
    args$prior_g<-getv("PriorGamma")[j,];args$prior_s<-getv("PriorSigma")[j,]
    args$p0<-getv("p0");args$bounds<-support$integration_support;args$prior_bounds<-support$prior_support
    args$family<-if(al)"al"else"exal";args$source_id<-paste0(route,"/",j);args$iteration<-0L
    initial<-do.call(qfe_update,args);payload<-initial$factor_metadata$payload
    payload$initialization<-list(kind="arbitrary_observed_history_only_initialization",route=route,source_index=j,historical_count=length(take),future_member_count=0L)
    initial<-qfe_as_legacy(qfe_new_factor(payload),require_committed=FALSE)
    initial$requested_support<-support$requested_support;initial$support_adjustment<-support$adjustment
    bundle<-qph_store_result(bundle,initial,j,0L,initialization=TRUE)
  }
  bundle$factor_initialization<-list(kind="arbitrary_observed_history_only_initialization",historical_count_per_source=counts,future_member_count_per_source=rep(0L,S))
  bundle
}

# Observed augmentation objective: the same terms as the legacy objective,
# with source-specific counts and no absent-response latent factors.
shared_quantile_observed_objective <- function(frame,route) {
  v<-function(key)get(key,frame,inherits=TRUE)
  y<-v("y");Tn<-ncol(y);g<-v("new.gamsig.out");u<-v("new.uts.out");s<-v("new.sts.out");theta<-v("new.theta.out")
  total<-0;count<-0L
  one<-function(j,yy,eta,eta2,ss,ss2,uu,iv) {
    ix<-is.finite(yy);yy<-yy[ix];eta<-rep(eta,length.out=length(ix))[ix];eta2<-rep(eta2,length.out=length(ix))[ix]
    ss<-ss[ix];ss2<-ss2[ix];uu<-uu[ix];iv<-iv[ix];n<-length(yy)
    z<-function(k)as.numeric(g[[k]][j,])
    -.5*n*z("E.log.sig.b")-.5*n*log(pi)-.5*sum(z("E.invb.inv.sigma")*iv*(yy^2-2*yy*eta+eta2))+
      sum((yy-eta)*(z("E.c.invb.absgam")*ss*iv+z("E.a.invb.inv.sigma")))-
      .5*sum(ss2*iv*z("E.c2.invb.absgam2.sigma"))-sum(z("E.c.a.invb.absgam")*ss)-
      .5*sum(z("E.a2.invb.inv.sigma")*uu)-n*z("E.log.sig")-sum(z("E.inv.sigma")*uu)-.5*sum(ss2)
  }
  for(j in seq_len(nrow(y))) {
    total<-total+one(j,y[j,],theta$exps[j,seq_len(Tn)],theta$exps2[j,seq_len(Tn)],s$E.sts[j,],s$E.sts2[j,],u$E.uts[j,],u$E.inv.uts[j,])
    count<-count+sum(is.finite(y[j,]))
    if(route!="U"&&j>1L) {
      yy<-v("ensembles")[[j-1L]];K<-nrow(yy)
      total<-total+one(j,as.numeric(yy),rep(theta$exps[j,Tn+seq_len(K)],ncol(yy)),rep(theta$exps2[j,Tn+seq_len(K)],ncol(yy)),
        as.numeric(v("new.sts.out_f")$E.sts[[j-1L]]),as.numeric(v("new.sts.out_f")$E.sts2[[j-1L]]),
        as.numeric(v("new.uts.out_f")$E.uts[[j-1L]]),as.numeric(v("new.uts.out_f")$E.inv.uts[[j-1L]]))
      count<-count+length(yy)
    }
  }
  total<-total-.5*sum(u$E.log.uts)+sum(u$tot.entrop)+sum(s$tot.entrop)+sum(g$E.prior.sig.gam)+sum(g$entrop)+theta$elbo.part
  if(route!="U")total<-total-.5*sum(unlist(v("new.uts.out_f")$E.log.uts))+sum(unlist(v("new.uts.out_f")$tot.entrop))+
    sum(unlist(v("new.sts.out_f")$tot.entrop))+theta$elbo.part_ens
  total/count/if(route=="U")1 else nrow(theta$sm)
}

# Independent dense precision check of the actual univariate state export.
# Discount innovations are first constructed by an independent observed-row
# forward calculation; a separate joint precision solve supplies the oracle.
shared_quantile_native_dense_check <- function(native,repo=getwd()) {
  d<-3L;S<-3L;Tn<-8L;m0<-c(-.1,.2,.3);C0<-matrix(.04,d,d)+diag(c(.5,.7,.8))
  G<-array(0,c(d,d,Tn));F<-array(0,c(d,S,Tn));V<-array(0,c(S,S,Tn));offset<-matrix(.03,S,Tn)
  y<-matrix(seq(.2,1.1,length.out=S*Tn),S,Tn);D<-matrix(.05,d,d)
  for(t in 1:Tn) {G[,,t]<-diag(c(.9,.96,1));F[,,t]<-matrix(seq(-.2,.7,length.out=d*S),d,S)+t*.005;V[,,t]<-matrix(.03,S,S)+diag(c(.2,.4,.6))}
  y[1,c(2,8)]<-NA;y[2,c(3,4)]<-NA;y[,5]<-NA
  args<-list(GG=G,m0=m0,C0=C0,ex_f=offset,ex_q=V,FF=F,y=y,ex_df_mat=D,ex_df_mat_k=D,
    Ones=matrix(1,d,d),p=d,J=S-1L,ppx=0L,TT=Tn,k=1L,dM=0L)
  actual<-do.call(native,args)
  oracle_env<-new.env(parent=baseenv());sys.source(file.path(repo,"R/model_audit/quantile_native_v3.R"),oracle_env)
  sequence<-list(m0=m0,C0=C0,H=list(matrix(numeric(),0,d)),G=list(diag(d)),Q=list(diag(d)),R=list(matrix(numeric(),0,0)),y=list(numeric()))
  mu<-m0;C<-C0;predicted<-list();filtered<-list()
  for(t in 1:Tn) {
    P<-G[,,t]%*%C%*%t(G[,,t]);W<-D*P+diag(1e-15,d);R<-P+W;a<-drop(G[,,t]%*%mu)
    keep<-which(is.finite(y[,t]));H<-t(matrix(F[,keep,t],d,length(keep)))
    noise<-matrix(V[keep,keep,t],length(keep),length(keep));obs<-y[keep,t]-offset[keep,t]
    predicted[[t]]<-list(mean=a,covariance=R)
    if(length(keep)) {K<-R%*%t(H)%*%solve(H%*%R%*%t(H)+noise);mu<-a+drop(K%*%(obs-drop(H%*%a)));C<-R-K%*%H%*%R} else {mu<-a;C<-R}
    C<-(C+t(C))/2;filtered[[t]]<-list(mean=mu,covariance=C)
    sequence$H[[t+1L]]<-H;sequence$G[[t+1L]]<-G[,,t];sequence$Q[[t+1L]]<-W
    sequence$R[[t+1L]]<-noise;sequence$y[[t+1L]]<-obs
  }
  reference<-oracle_env$qnative_dense(sequence,"solve")
  mean_error<-max(abs(actual$sm-do.call(cbind,reference$means[-1L])))
  cov_error<-max(vapply(1:Tn,function(t)max(abs(actual$sC[,,t]-reference$covs[[t+1L]])),0))
  filtered_error<-max(vapply(1:Tn,function(t)max(abs(actual$fm[,t]-filtered[[t]]$mean)),0))
  absent_error<-max(abs(actual$fm[,5]-predicted[[5]]$mean),abs(actual$fC[,,5]-predicted[[5]]$covariance))
  shared_quantile_require(max(mean_error,cov_error,filtered_error,absent_error)<1e-10,"Actual masked state kernel differs from independent dense Gaussian posterior")
  list(mean_error=mean_error,covariance_error=cov_error,filtered_mean_error=filtered_error,
    absent_day_error=absent_error,tolerance=1e-10,observation_counts=rowSums(is.finite(y)))
}

shared_quantile_fixture_frame <- function(inputs, fixture) {
  shared_quantile_require(is.list(inputs$legacy_frame), "Require mapped legacy_frame")
  shared_quantile_require(dir.exists(fixture), "Require an existing synthetic fixture directory")
  manifest <- file.path(fixture,"fixture_manifest.json")
  spec <- jsonlite::read_json(manifest,simplifyVector=TRUE)
  shared_quantile_require(identical(spec$kind,"deterministic_synthetic"), "Require a deterministic synthetic fixture")
  shared_quantile_require(isTRUE(inputs$binding$synthetic_fixture), "Only explicitly synthetic shared inputs are authorized")
  frame <- inputs$legacy_frame
  shared_quantile_require(is.matrix(frame$Y) && ncol(frame$Y)==spec$history_rows &&
    nrow(frame$X)==spec$history_rows && nrow(frame$X_f)==28L,
    "Shared quantile history/forecast dimensions differ")
  shared_quantile_require(all(rownames(frame$Y) %in% c("USGS","GloFAS","NWS3.0")),
    "Quantile observations require named legacy sources")
  expected<-if(nrow(frame$Y)==1L)"USGS"else c("USGS","GloFAS","NWS3.0")
  shared_quantile_require(identical(rownames(frame$Y),expected)&&
    identical(dim(frame$observed_mask),dim(frame$Y))&&is.logical(frame$observed_mask)&&!anyNA(frame$observed_mask)&&
    identical(unname(frame$observed_mask),unname(is.finite(frame$Y))),"Quantile source order or observation masks disagree")
  path <- file.path(fixture,"shared_quantile_input.rds")
  shared_quantile_require(!file.exists(path), "Shared synthetic input path already exists")
  saveRDS(list(kind="shared_quantile_synthetic_input",synthetic_fixture=TRUE,
    legacy_frame=frame,input_binding=inputs$binding),path,compress="xz")
  spec$files[[basename(path)]] <- shared_quantile_hash(path)
  jsonlite::write_json(spec,manifest,pretty=TRUE,auto_unbox=TRUE,digits=17)
  normalizePath(path,mustWork=TRUE)
}

shared_quantile_run <- function(repo, fixture, out, variant, probability,
    input_path=NULL, phase="fit", mask_mode=!is.null(input_path)) {
  shared_quantile_require(grepl("^(AL|exAL)-(U-T1|M-T0|M-T1)$",variant), "Unknown AL/exAL variant")
  shared_quantile_require(probability %in% c(.05,.2,.35,.5,.65,.8,.95), "Use the declared seven probabilities")
  shared_quantile_require(phase %in% c("dispatch","fit","sample"), "Invalid adapter phase")
  repo <- normalizePath(repo,mustWork=TRUE); fixture <- normalizePath(fixture,mustWork=TRUE)
  shared_quantile_require(!file.exists(out) && !dir.exists(out), "Require a new output directory")
  route <- if(grepl("-U-T1$",variant)) "U" else if(grepl("-M-T0$",variant)) "drop" else "keep"
  family <- if(startsWith(variant,"AL-")) "al" else "exal"
  oldwd <- getwd(); oldenv <- Sys.getenv(); on.exit(setwd(oldwd))
  on.exit({newkeys<-setdiff(names(Sys.getenv()),names(oldenv));if(length(newkeys))Sys.unsetenv(newkeys);do.call(Sys.setenv,as.list(oldenv))},add=TRUE)
  setwd(repo)
  Sys.setenv(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
    CALIBRATION_CODE_ROOT=repo,MODEL_AUDIT_CAPTURE_MODE="full")
  if(!is.null(input_path)) Sys.setenv(SHARED_QUANTILE_INPUT_RDS=normalizePath(input_path,mustWork=TRUE)) else {
    Sys.unsetenv(c("SHARED_QUANTILE_INPUT_RDS","CALIBRATION_INPUT_SPEC"))
  }
  if(!is.null(input_path)&&phase=="sample"&&anyNA(readRDS(input_path)$legacy_frame$Y))
    stop("Historical latent sampling at absent observations is not qualified; use fitting followed by forecast marginal production",call.=FALSE)
  Sys.setenv(SHARED_QUANTILE_MASK_MODE=if(mask_mode)"exact_observed"else"disabled")
  adapter_args <- c(route,family,phase,fixture,out,as.character(probability),"short","structured_ig")
  owner <- new.env(parent=globalenv())
  owner$commandArgs <- function(trailingOnly=FALSE)if(trailingOnly)adapter_args else base::commandArgs(FALSE)
  elapsed <- system.time(base::source(file.path(repo,"scripts/run_quantile_audit_integration.R"),local=owner))
  evidence <- jsonlite::read_json(file.path(out,"evidence.json"),simplifyVector=FALSE)
  shared_quantile_require(all(vapply(evidence$rows,function(x)identical(x$status,"pass"),logical(1))),
    paste("Actual quantile driver did not pass:",paste(vapply(evidence$rows,function(x)x$detail,""),collapse="; ")))
  cap <- readRDS(file.path(out,if(phase=="dispatch")"initialization.rds" else if(phase=="fit")"loop_exit.rds" else "after_sampling.rds"))
  list(capture=cap,evidence=evidence,variant=variant,probability=probability,
    elapsed_seconds=unname(elapsed[["elapsed"]]),output=normalizePath(out),
    actual_driver=TRUE,source_adopted=FALSE,real_data_fitting_authorized=FALSE,
    converged_claim=FALSE,sweeps=4L,owner=owner)
}

shared_quantile_location_draws <- function(result,n_draws=64L,seed=4811L) {
  cap <- result$capture; scope <- cap$local_scope; theta <- cap$new.theta.out
  meta<-if(grepl("-U-T1$",result$variant))theta$covariate_state else theta$direct_regression_metadata
  if(is.null(meta)&&grepl("-U-T1$",result$variant))meta<-scope$univ_covariate_state
  shared_quantile_require(is.list(meta), "Actual fitted direct-regression metadata is required")
  set.seed(seed)
  draw_normal <- function(m,C,n) {
    E<-eigen((C+t(C))/2,symmetric=TRUE)
    shared_quantile_require(min(E$values)>-1e-9*max(1,max(abs(E$values))),"State covariance is not positive semidefinite")
    m+E$vectors%*%diag(sqrt(pmax(E$values,0)),length(m))%*%matrix(stats::rnorm(length(m)*n),length(m),n)
  }
  if(grepl("-U-T1$",result$variant)) {
    source(file.path(Sys.getenv("CALIBRATION_CODE_ROOT",getwd()),"R/unified/univar_quantile_direct.R"),local=TRUE)
    Tn <- ncol(theta$sm); endpoints<-draw_normal(theta$sm[,Tn],theta$sC[,,Tn],n_draws)
    return(univar_quantile_direct_forecast_draws(meta,endpoints,
      theta$sm[,Tn],theta$sC[,,Tn]))
  }
  out<-matrix(NA_real_,n_draws,28L);cursor<-0L
  for(s in seq_along(theta$sm_ens)) {
    means<-theta$sm_ens[[s]];covs<-theta$sC_ens[[s]]
    for(h in seq_len(ncol(means))) {
      global<-cursor+h; H<-meta$gauge_loadings_forecast[[s]][h,]
      out[,global]<-drop(crossprod(H,draw_normal(means[,h],covs[,,h],n_draws)))
    }
    cursor<-cursor+ncol(means)
  }
  shared_quantile_require(cursor==28L&&all(is.finite(out)),"Incomplete actual quantile forecast locations")
  out
}
