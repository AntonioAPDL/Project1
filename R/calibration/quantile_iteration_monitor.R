# Diagnostics for the implemented AL/exAL iteration. Observation is read-only;
# an explicit opt-in policy can replace only the loop stopping condition.
# Statistical updates, settings and legacy stopping flags remain unchanged.
qim_need <- function(ok, message) if (!isTRUE(ok)) stop(message, call.=FALSE)
qim_get <- function(frame, name, default=NULL) get0(name, frame, inherits=TRUE, ifnotfound=default)
qim_hash <- function(x) digest::digest(x, algo="sha256", serializeVersion=2L)
qim_preserve_rng <- function(fn) {
  kind <- RNGkind(); present <- exists(".Random.seed", .GlobalEnv, inherits=FALSE)
  seed <- if(present)get(".Random.seed",.GlobalEnv)else NULL
  on.exit({do.call(RNGkind,as.list(kind));if(present)assign(".Random.seed",seed,.GlobalEnv)else
    if(exists(".Random.seed",.GlobalEnv,inherits=FALSE))rm(".Random.seed",envir=.GlobalEnv)},add=TRUE)
  fn()
}
qim_state <- function(frame) {
  theta <- qim_get(frame,"new.theta.out"); g <- qim_get(frame,"new.gamsig.out")
  blocks <- list(history=list(mean=theta$sm,covariance=theta$sC))
  if(length(theta$sm_ens))for(i in seq_along(theta$sm_ens))
    blocks[[paste0("forecast_segment_",i)]] <- list(mean=theta$sm_ens[[i]],covariance=theta$sC_ens[[i]])
  innovation<-qim_get(frame,"new.covs_list")
  if(length(innovation))for(i in seq_along(innovation)) {
    C<-innovation[[i]]
    qim_need(length(dim(C))==3L,"Innovation covariance diagnostic layout changed")
    blocks[[paste0("innovation_segment_",i)]]<-list(
      mean=matrix(0,nrow(C),dim(C)[3L]),covariance=C)
  }
  latent <- list()
  for(name in c("new.sts.out","new.uts.out","new.sts.out_f","new.uts.out_f")) {
    object <- qim_get(frame,name)
    for(field in intersect(names(object),c("E.sts","E.sts2","E.uts","E.inv.uts")))
      latent[[paste(name,field,sep="/")]] <- as.numeric(unlist(object[[field]]))
  }
  factor_moments<-as.numeric(unlist(lapply(g$factors,function(f)c(f$payload$moments,list(entrop=f$payload$entropy)))))
  list(blocks=blocks,sigma=as.numeric(g$E.sigma),gamma=as.numeric(g$E.gam),latent=latent,
    factor_moments=factor_moments)
}
qim_compare <- function(old,new) {
  qim_need(identical(names(old$blocks),names(new$blocks)),"State diagnostic layout changed")
  answer <- list()
  for(name in names(new$blocks)) {
    a <- old$blocks[[name]]; b <- new$blocks[[name]]
    qim_need(identical(dim(a$mean),dim(b$mean)) && identical(dim(a$covariance),dim(b$covariance)) &&
      all(is.finite(c(a$mean,b$mean,a$covariance,b$covariance))),"Invalid state diagnostic moments")
    d <- nrow(b$mean); n <- ncol(b$mean)
    av <- matrix(a$covariance,d*d,n);bv<-matrix(b$covariance,d*d,n)
    diagonal <- seq_len(d)+(seq_len(d)-1L)*d
    variance <- pmax(av[diagonal,,drop=FALSE],bv[diagonal,,drop=FALSE])
    qim_need(min(variance)>= -1e-10,"Negative diagnostic marginal variance")
    positive <- variance[variance>0]
    floor <- 1e-12*max(1,if(length(positive))stats::median(positive)else 1)
    delta <- (b$mean-a$mean)/sqrt(pmax(variance,floor))
    cov_relative <- sqrt(colSums((bv-av)^2))/pmax(sqrt(colSums(av^2)),1e-12)
    answer[[name]] <- list(mean_sd_rms=sqrt(mean(delta^2)),mean_sd_max=max(abs(delta)),
      covariance_relative_rms=sqrt(mean(cov_relative^2)),covariance_relative_max=max(cov_relative),
      mean_absolute_rms=sqrt(mean((b$mean-a$mean)^2)),
      legacy_energy_change=abs(sum(b$mean^2)-sum(a$mean^2)),variance_floor=floor)
  }
  answer$sigma_relative_by_source <- abs(new$sigma-old$sigma)/pmax(abs(old$sigma),abs(new$sigma),1e-12)
  answer$gamma_scaled_by_source <- abs(new$gamma-old$gamma)/pmax(1,abs(old$gamma),abs(new$gamma))
  latent <- lapply(names(new$latent),function(name) {
    a<-old$latent[[name]];b<-new$latent[[name]]
    qim_need(length(a)==length(b) && identical(is.finite(a),is.finite(b)),"Latent diagnostic mask changed")
    keep<-is.finite(a);z<-abs(b[keep]-a[keep])/pmax(1e-12,abs(a[keep]),abs(b[keep]))
    list(maximum=if(length(z))max(z)else 0,rms=if(length(z))sqrt(mean(z^2))else 0,
      observed=length(z),absent=sum(!keep))
  });names(latent)<-names(new$latent);answer$latent<-latent
  answer$consumed_factor_moment_max<-if(length(new$factor_moments))
    max(abs(new$factor_moments-old$factor_moments)/pmax(1,abs(new$factor_moments),abs(old$factor_moments)))else 0
  answer
}

# Independent per-observation expansion of the same augmented kernel. State
# contributions remain labelled legacy diagnostics, not a certified full ELBO.
qim_objective <- function(frame,route) {
  v<-function(name)qim_get(frame,name);y<-v("y");theta<-v("new.theta.out");g<-v("new.gamsig.out")
  u<-v("new.uts.out");s<-v("new.sts.out");Tn<-ncol(y)
  pieces<-list();counts<-numeric(nrow(y))
  block<-function(j,yy,eta,eta2,ss,ss2,uu,iv,kind) {
    keep<-is.finite(yy);N<-sum(keep);counts[j]<<-counts[j]+N
    eta<-rep(eta,length.out=length(yy))[keep];eta2<-rep(eta2,length.out=length(yy))[keep]
    yy<-yy[keep];ss<-ss[keep];ss2<-ss2[keep];uu<-uu[keep];iv<-iv[keep]
    z<-function(name)as.numeric(g[[name]][j,])
    residual<-yy-eta;residual2<-yy^2-2*yy*eta+eta2
    data.frame(source=j,block=kind,N=N,
      gaussian_normalization=-N/2*(log(pi)+z("E.log.sig.b")),
      residual_quadratic=-.5*z("E.invb.inv.sigma")*sum(iv*residual2),
      residual_linear=sum(residual*(z("E.c.invb.absgam")*ss*iv+z("E.a.invb.inv.sigma"))),
      skew_quadratic=-.5*z("E.c2.invb.absgam2.sigma")*sum(ss2*iv),
      skew_cross=-z("E.c.a.invb.absgam")*sum(ss),
      exponential_quadratic=-.5*z("E.a2.invb.inv.sigma")*sum(uu),
      exponential_prior=-N*z("E.log.sig")-z("E.inv.sigma")*sum(uu),
      half_normal_kernel=-.5*sum(ss2))
  }
  for(j in seq_len(nrow(y))) {
    pieces[[length(pieces)+1L]]<-block(j,y[j,],theta$exps[j,seq_len(Tn)],theta$exps2[j,seq_len(Tn)],
      s$E.sts[j,],s$E.sts2[j,],u$E.uts[j,],u$E.inv.uts[j,],"history")
    if(route!="U" && j>1L){
      yy<-v("ensembles")[[j-1L]];n<-nrow(yy);m<-ncol(yy)
      pieces[[length(pieces)+1L]]<-block(j,as.numeric(yy),rep(theta$exps[j,Tn+seq_len(n)],m),
        rep(theta$exps2[j,Tn+seq_len(n)],m),as.numeric(v("new.sts.out_f")$E.sts[[j-1L]]),
        as.numeric(v("new.sts.out_f")$E.sts2[[j-1L]]),as.numeric(v("new.uts.out_f")$E.uts[[j-1L]]),
        as.numeric(v("new.uts.out_f")$E.inv.uts[[j-1L]]),"forecast_members")
    }
  }
  terms<-do.call(rbind,pieces)
  latent_entropy<-sum(u$tot.entrop)+sum(s$tot.entrop)
  latent_logv<--.5*sum(u$E.log.uts)
  state<-theta$elbo.part
  if(route!="U") {
    latent_entropy<-latent_entropy+sum(unlist(v("new.uts.out_f")$tot.entrop))+sum(unlist(v("new.sts.out_f")$tot.entrop))
    latent_logv<-latent_logv-.5*sum(unlist(v("new.uts.out_f")$E.log.uts))
    state<-state+theta$elbo.part_ens
  }
  factor_prior<-sum(g$E.prior.sig.gam);factor_entropy<-sum(g$entrop)
  unscaled<-sum(as.matrix(terms[,setdiff(names(terms),c("source","block","N")),drop=FALSE]))+
    latent_entropy+latent_logv+factor_prior+factor_entropy+state
  denominator<-sum(counts)*if(route=="U")1 else nrow(theta$sm)
  scalar<-shared_quantile_observed_objective(frame,route)
  qim_need(abs(unscaled/denominator-scalar)<=1e-9*max(1,abs(scalar)),"Objective decomposition differs from existing arithmetic")
  list(observation_terms=terms,source_counts=counts,latent_entropy=latent_entropy,
    latent_log_v=latent_logv,scale_skew_prior=factor_prior,scale_skew_entropy=factor_entropy,
    legacy_state_component=state,unscaled=unscaled,denominator=denominator,
    legacy_scalar=scalar,classification="legacy_augmented_objective_with_native_state_proxy",
    certified_fixed_model_ELBO=FALSE)
}
qim_default_tolerances <- function() list(mean_sd_rms=1e-4,mean_sd_max=1e-3,
  covariance_relative_max=1e-4,sigma_relative=1e-4,gamma_scaled=1e-4,
  consumed_factor_moments=1e-4,latent_relative=1e-3)
qim_screen <- function(metrics,tolerance=qim_default_tolerances()) {
  if(is.null(metrics))return(FALSE)
  blocks<-metrics[!names(metrics)%in%c("sigma_relative_by_source","gamma_scaled_by_source","latent","consumed_factor_moment_max")]
  isTRUE(all(vapply(blocks,function(x)all(is.finite(unlist(x))) &&
    x$mean_sd_rms<tolerance$mean_sd_rms && x$mean_sd_max<tolerance$mean_sd_max &&
    x$covariance_relative_max<tolerance$covariance_relative_max,FALSE)) &&
    all(metrics$sigma_relative_by_source<tolerance$sigma_relative) &&
    all(metrics$gamma_scaled_by_source<tolerance$gamma_scaled) &&
    metrics$consumed_factor_moment_max<tolerance$consumed_factor_moments &&
    all(vapply(metrics$latent,function(x)x$maximum<tolerance$latent_relative,FALSE)))
}
qim_new <- function(route,probability,out,checkpoints,predict=NULL) {
  object<-new.env(parent=emptyenv());object$previous<-NULL;object$rows<-0L;object$last<-NULL
  path<-Sys.getenv("QUANTILE_ITERATION_POLICY","")
  object$policy<-if(nzchar(path))jsonlite::read_json(path,simplifyVector=TRUE)else
    list(mode="legacy",minimum_sweeps=10L,consecutive=5L,tolerances=qim_default_tolerances())
  qim_need(object$policy$mode %in% c("legacy","scaled_map_v1") &&
    object$policy$minimum_sweeps>=1L && object$policy$consecutive>=2L &&
    identical(names(object$policy$tolerances),names(qim_default_tolerances())) &&
    all(is.finite(unlist(object$policy$tolerances))) &&
    all(unlist(object$policy$tolerances)>0),"Invalid numerical monitoring policy")
  object$streak<-0L;object$finished<-FALSE;object$first_legacy_satisfied<-NULL
  object$start<-function(frame)object$previous<-NULL
  object$continue<-function(frame)qim_get(frame,"iter") <
    qim_get(frame,if(route=="U")"max_iter"else"DISC_GAMSIG_MAX_ITER") && !object$finished
  object$end<-function(frame) {
    current<-qim_state(frame);iter<-as.integer(qim_get(frame,"iter"))
    metrics<-if(is.null(object$previous))NULL else qim_compare(object$previous,current)
    screen<-qim_screen(metrics,object$policy$tolerances)
    object$streak<-if(screen)object$streak+1L else 0L
    object$finished<-object$policy$mode=="scaled_map_v1" && iter>=object$policy$minimum_sweeps &&
      object$streak>=object$policy$consecutive
    legacy_current<-if(route=="U") iter>=qim_get(frame,"min_total_iters",1L) &&
      (qim_get(frame,"crit_ELBO")+qim_get(frame,"conv.check"))<qim_get(frame,"tol2") else
      all(vapply(c("conv_elbo","conv_state","conv_sigma","conv_gamma","conv_min_updates","conv_min_iters"),
        function(key)isTRUE(qim_get(frame,key,FALSE)),FALSE))
    if(legacy_current && is.null(object$first_legacy_satisfied))object$first_legacy_satisfied<-iter
    row<-list(iteration=iter,metrics=metrics,scaled_map_screen=screen,
      sustained_scaled_map_screen=object$finished,legacy_current=legacy_current,
      objective=qim_get(frame,"ELBO"),legacy_flag=qim_get(frame,"FLAG"),
      state_digest=qim_hash(current),source_counts=vapply(qim_get(frame,"new.gamsig.out")$factors,
        function(f)f$payload$statistics$N,0))
    object$previous<-current;object$rows<-object$rows+1L;object$last<-row
    cat(jsonlite::toJSON(row,auto_unbox=TRUE,digits=NA,null="null",na="null"),"\n",
      file=file.path(out,"iteration_metrics.jsonl"),append=TRUE)
    if(iter %in% checkpoints || object$finished ||
        (object$policy$mode=="legacy" && identical(row$legacy_flag,FALSE))) {
      detail<-qim_objective(frame,route)
      jsonlite::write_json(detail,file.path(out,sprintf("objective_%04d.json",iter)),
        auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
      if(is.function(predict))qim_preserve_rng(function(){
        prediction<-predict(frame)
        saveRDS(list(iteration=iter,forecast_log1p=prediction,probability=probability,
          status="single_quantile_model_diagnostic_only",verification_read=FALSE),
          file.path(out,sprintf("prediction_%04d.rds",iter)),compress="gzip")
      })
    }
    invisible(NULL)
  }
  object
}
qim_witness <- function(frame,body,monitor,out) {
  # Deep-copy numerical scope so even native in-place writes cannot touch the
  # returned fit. Functions keep their qualified source owner.
  clone<-new.env(parent=parent.env(frame));keys<-ls(frame,all.names=TRUE)
  for(name in keys) {
    value<-get(name,frame,inherits=FALSE)
    if(is.atomic(value)||is.list(value))assign(name,unserialize(serialize(value,NULL,version=2L)),clone)
    else if(is.function(value)){
      if(identical(environment(value),frame))environment(value)<-clone
      assign(name,value,clone)
    }
  }
  for(name in c("max_iter","DISC_GAMSIG_MAX_ITER"))
    if(!is.null(qim_get(clone,name)))assign(name,as.integer(qim_get(clone,name))+1L,clone)
  before<-qim_state(frame);signature<-qim_hash(before)
  qim_preserve_rng(function()eval(body,clone))
  after<-qim_state(clone)
  qim_need(identical(signature,qim_hash(qim_state(frame))),"Witness altered accepted fit")
  record<-list(kind="one_additional_implemented_sweep_v1",original_iteration=qim_get(frame,"iter"),
    witness_iteration=qim_get(clone,"iter"),original_state_digest=signature,
    witness_state_digest=qim_hash(after),metrics=qim_compare(before,after),
    original_unchanged=TRUE,accepted_fit_replaced=FALSE,
    scaled_map_screen=qim_screen(qim_compare(before,after),if(is.null(monitor))qim_default_tolerances()else monitor$policy$tolerances),
    theta_update=qim_get(clone,"theta_update"),frozen=qim_get(clone,"gamsig_frozen_now",FALSE),
    policy="same implemented update and guards; witness is not a new posterior or an ELBO guarantee")
  jsonlite::write_json(record,file.path(out,"witness.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
  invisible(record)
}
